"""Razorpay flow. HTTP calls to Razorpay are mocked; signatures are computed for real."""
import hashlib
import hmac
import json
from datetime import timedelta
from unittest.mock import Mock, patch

import pytest
import requests
from django.utils import timezone
from rest_framework.test import APIClient

from market.models import Booking, PaymentEvent
from market.services import reserve

pytestmark = pytest.mark.django_db
KEY_SECRET = 'key-secret'
HOOK_SECRET = 'hook-secret'


@pytest.fixture(autouse=True)
def razorpay(settings):
    settings.RAZORPAY_KEY_ID = 'rzp_test_abc'
    settings.RAZORPAY_KEY_SECRET = KEY_SECRET
    settings.RAZORPAY_WEBHOOK_SECRET = HOOK_SECRET


@pytest.fixture
def api():
    """Every outgoing Razorpay request goes through this mock."""
    with patch('market.payments.requests.request') as request:
        yield request


@pytest.fixture
def paid(session):
    session.price_paise = 49900
    session.save()
    return session


@pytest.fixture
def pending(member, paid):
    return Booking.objects.create(user=member, session=paid, status='pending', amount_paise=49900,
                                  order_id='order_1', hold_until=timezone.now() + timedelta(minutes=30))


def reply(data):
    return Mock(json=Mock(return_value=data), raise_for_status=Mock())


def payment(**changes):
    return {'id': 'pay_1', 'order_id': 'order_1', 'amount': 49900, 'currency': 'INR',
            'status': 'captured', 'amount_refunded': 0, **changes}


def sign(secret, message):
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()


def verify(client, payment_id='pay_1', order_id='order_1', signature=None):
    return client.post('/api/payments/verify/', {
        'razorpay_order_id': order_id, 'razorpay_payment_id': payment_id,
        'razorpay_signature': signature or sign(KEY_SECRET, f'order_1|{payment_id}')}, format='json')


def webhook(entity, event='payment.captured', event_id='evt_1', secret=HOOK_SECRET):
    body = json.dumps({'entity': 'event', 'event': event, 'payload': {'payment': {'entity': entity}}})
    return APIClient().post('/api/payments/webhook/', data=body, content_type='application/json',
                            HTTP_X_RAZORPAY_SIGNATURE=sign(secret, body), HTTP_X_RAZORPAY_EVENT_ID=event_id)


def book(client, session):
    return client.post(f'/api/sessions/{session.pk}/book/')


def calls(api):
    return [(c.args[0], c.args[1].removeprefix('https://api.razorpay.com/v1')) for c in api.call_args_list]


# --- Starting a payment ---

@pytest.mark.parametrize('key_id,secret', [('', ''), ('rzp_live_abc', 'x'), ('rzp_test_abc', '')])
def test_needs_test_keys(member_client, paid, settings, key_id, secret):
    settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET = key_id, secret
    assert book(member_client, paid).status_code == 503
    assert Booking.objects.count() == 0
    assert APIClient().get('/api/auth/config/').data['payments_enabled'] is False


def test_booking_creates_order_with_server_price(api, member_client, paid):
    api.return_value = reply({'id': 'order_1'})
    response = book(member_client, paid)
    assert response.data['booking']['status'] == 'pending'
    assert response.data['checkout']['order_id'] == 'order_1'
    assert response.data['checkout']['amount'] == 49900
    assert KEY_SECRET not in json.dumps(response.data, default=str)
    sent = api.call_args.kwargs['json']
    assert (sent['amount'], sent['currency']) == (49900, 'INR') and len(sent['receipt']) <= 40


def test_booking_again_resumes_the_same_order(api, member_client, paid, pending):
    api.return_value = reply({'items': [payment(status='failed')]})
    assert book(member_client, paid).data['checkout']['order_id'] == 'order_1'
    assert calls(api) == [('GET', '/orders/order_1/payments')] and Booking.objects.count() == 1


def test_provider_outage_releases_the_seat(api, member_client, paid):
    api.side_effect = requests.ConnectionError()
    assert book(member_client, paid).status_code == 503
    assert Booking.objects.count() == 0


# --- Confirming from the browser ---

def test_verified_payment_confirms_booking(api, member_client, pending):
    api.return_value = reply(payment())
    assert verify(member_client).data['status'] == 'confirmed'
    assert verify(member_client).data['status'] == 'confirmed'
    assert calls(api) == [('GET', '/payments/pay_1')]  # The repeat needs no provider call.


def test_authorized_payment_is_captured(api, member_client, pending):
    api.side_effect = [reply(payment(status='authorized')), reply(payment())]
    assert verify(member_client).data['status'] == 'confirmed'
    assert calls(api)[1] == ('POST', '/payments/pay_1/capture')


def test_forged_signature_rejected(api, member_client, pending):
    assert verify(member_client, signature='0' * 64).status_code == 400
    pending.refresh_from_db()
    assert pending.status == 'pending'
    api.assert_not_called()


def test_only_the_buyer_can_verify(api, creator_client, pending):
    assert verify(creator_client).status_code == 404
    assert APIClient().post('/api/payments/verify/', {}, format='json').status_code == 401
    api.assert_not_called()


def test_malformed_verify_request_rejected(api, member_client, pending):
    assert member_client.post('/api/payments/verify/', {}, format='json').status_code == 400
    assert verify(member_client, payment_id='../orders').status_code == 400
    api.assert_not_called()


@pytest.mark.parametrize('changes', [
    {'amount': 100}, {'currency': 'USD'}, {'order_id': 'order_other'}, {'status': 'failed'}, {'amount_refunded': 49900}])
def test_payment_that_does_not_match_never_confirms(api, member_client, pending, changes):
    api.return_value = reply(payment(**changes))
    assert verify(member_client).status_code == 400
    pending.refresh_from_db()
    assert pending.status == 'pending' and pending.payment_id == ''


def test_payment_recovered_when_browser_closed_early(api, member_client, paid, pending):
    api.return_value = reply({'items': [payment(status='failed', id='pay_0'), payment()]})
    response = book(member_client, paid)
    assert response.data['booking']['status'] == 'confirmed' and response.data['checkout'] is None


# --- Late payments ---

def lapse(booking):
    booking.hold_until = timezone.now() - timedelta(minutes=1)
    booking.save()


def test_late_payment_confirms_when_seat_is_free(api, member_client, pending):
    lapse(pending)
    api.return_value = reply(payment())
    assert verify(member_client).data['status'] == 'confirmed'


def test_late_payment_refunded_when_full(api, member_client, other, paid, pending):
    lapse(pending)
    paid.capacity = 1
    paid.save()
    Booking.objects.create(user=other, session=paid, status='confirmed')
    api.side_effect = [reply(payment()), reply({'id': 'rfnd_1'})]
    assert verify(member_client).data['status'] == 'cancelled'
    assert calls(api)[1] == ('POST', '/payments/pay_1/refund')
    assert api.call_args.kwargs['headers']['X-Refund-Idempotency'] == f'refund-{pending.pk}'
    # The webhook for the same payment must not refund again or revive the booking.
    Booking.objects.filter(user=other).update(status='cancelled')
    assert webhook(payment()).status_code == 200
    pending.refresh_from_db()
    assert pending.status == 'cancelled' and api.call_count == 2


def test_late_payment_refunded_when_user_already_rebooked(api, member, member_client, paid, pending):
    lapse(pending)
    api.return_value = reply({'id': 'order_2'})
    assert reserve(member, paid.pk).order_id == 'order_2'
    api.side_effect = [reply(payment()), reply({'id': 'rfnd_1'})]
    assert verify(member_client).data['status'] == 'cancelled'


# --- Webhook ---

@pytest.mark.parametrize('event', ['payment.captured', 'order.paid'])
def test_webhook_confirms_once(pending, event):
    assert webhook(payment(), event).status_code == 200
    assert webhook(payment(), event).status_code == 200
    pending.refresh_from_db()
    assert pending.status == 'confirmed' and PaymentEvent.objects.count() == 1


def test_webhook_rejects_bad_signature(pending):
    assert webhook(payment(), secret='wrong').status_code == 400
    pending.refresh_from_db()
    assert pending.status == 'pending'


def test_webhook_rejects_wrong_amount(pending):
    assert webhook(payment(amount=100)).status_code == 400
    pending.refresh_from_db()
    assert pending.status == 'pending' and PaymentEvent.objects.count() == 0


def test_webhook_ignores_unrelated_events(pending):
    assert webhook(payment(status='failed'), 'payment.failed').status_code == 200
    assert webhook(payment(order_id='order_other')).status_code == 200
    pending.refresh_from_db()
    assert pending.status == 'pending'


def test_webhook_without_secret_is_disabled(settings):
    settings.RAZORPAY_WEBHOOK_SECRET = ''
    assert webhook(payment()).status_code == 503
