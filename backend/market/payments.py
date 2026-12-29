"""Small Razorpay client: orders, payments, refunds and signature checks (test mode only)."""
import hashlib
import hmac

import requests
from django.conf import settings
from rest_framework.exceptions import APIException

API = 'https://api.razorpay.com/v1'
CURRENCY = 'INR'


class ProviderUnavailable(APIException):
    status_code = 503
    default_detail = 'Payment provider unavailable. Please retry shortly.'


def enabled():
    """Live keys are deliberately rejected: this project is a test integration."""
    return settings.RAZORPAY_KEY_ID.startswith('rzp_test_') and bool(settings.RAZORPAY_KEY_SECRET)


def _call(method, path, **kwargs):
    if not enabled():
        raise ProviderUnavailable('Razorpay test mode has not been configured. Free sessions remain available.')
    try:
        response = requests.request(method, API + path, timeout=10,
                                    auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET), **kwargs)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ProviderUnavailable() from exc


def create_order(booking):
    # Razorpay rejects a repeated receipt, so one booking can never get two orders.
    return _call('POST', '/orders', json={
        'amount': booking.amount_paise, 'currency': CURRENCY,
        'receipt': str(booking.pk), 'notes': {'booking_id': str(booking.pk)}})


def fetch_payment(payment_id):
    return _call('GET', f'/payments/{payment_id}')


def order_payments(order_id):
    return _call('GET', f'/orders/{order_id}/payments').get('items', [])


def capture(payment):
    """Accounts without automatic capture leave a successful payment 'authorized'."""
    if payment.get('status') != 'authorized':
        return payment
    return _call('POST', f"/payments/{payment['id']}/capture",
                 json={'amount': payment['amount'], 'currency': payment['currency']})


def refund(payment_id, booking):
    return _call('POST', f'/payments/{payment_id}/refund', json={},
                 headers={'X-Refund-Idempotency': f'refund-{booking.pk}'})


def _signature_matches(secret, message, supplied):
    if not secret or not isinstance(supplied, str):
        return False
    expected = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), supplied.encode())


def checkout_signature_valid(order_id, payment_id, signature):
    return _signature_matches(settings.RAZORPAY_KEY_SECRET, f'{order_id}|{payment_id}'.encode(), signature)


def webhook_signature_valid(body, signature):
    return _signature_matches(settings.RAZORPAY_WEBHOOK_SECRET, body, signature)
