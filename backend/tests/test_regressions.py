"""Edge cases found while running the full stack end to end."""
from datetime import timedelta
import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient
from market.models import Booking
from market.services import process_event, reserve

pytestmark = pytest.mark.django_db


def url(session):
    return f'/api/sessions/{session.pk}/'


def test_started_session_can_still_be_unpublished(creator_client, session):
    session.starts_at = timezone.now() - timedelta(hours=1)
    session.save()
    response = creator_client.patch(url(session), {'published': False}, format='json')
    assert response.status_code == 200, response.data


def test_resending_unchanged_start_time_is_not_a_reschedule(creator_client, member, session):
    """The browser's datetime input drops seconds, so an unchanged time arrives truncated."""
    session.starts_at = session.starts_at.replace(second=42, microsecond=1234)
    session.save()
    reserve(member, session.pk)
    truncated = session.starts_at.replace(second=0, microsecond=0)
    response = creator_client.patch(
        url(session), {'title': 'Renamed', 'starts_at': truncated.isoformat()}, format='json')
    assert response.status_code == 200, response.data


def test_cannot_move_session_into_the_past(creator_client, session):
    past = timezone.now() - timedelta(hours=1)
    response = creator_client.patch(url(session), {'starts_at': past.isoformat()}, format='json')
    assert response.status_code == 400


def test_stale_access_cookie_does_not_hide_public_catalog(session):
    client = APIClient()
    client.cookies['access'] = 'not-a-valid-token'
    assert client.get('/api/sessions/').status_code == 200
    assert client.get(url(session)).status_code == 200
    assert client.get('/api/profile/').status_code == 401


def test_oauth_callback_handles_non_ascii_state(settings):
    settings.GITHUB_CLIENT_ID = 'client'
    settings.GITHUB_CLIENT_SECRET = 'secret'
    client = APIClient()
    client.get('/api/auth/github/start/')
    response = client.get('/api/auth/github/callback/', {'state': 'é', 'code': 'x'})
    assert response.status_code == 302 and 'invalid-state' in response.url


def test_attendee_and_owner_can_open_unpublished_session(creator_client, member_client, member, session):
    reserve(member, session.pk)
    session.published = False
    session.save()
    assert member_client.get(url(session)).status_code == 200
    assert creator_client.get(url(session)).status_code == 200
    assert APIClient().get(url(session)).status_code == 404


def test_webhook_with_malformed_booking_id_is_rejected_cleanly():
    event = {'id': 'evt_bad', 'type': 'checkout.session.completed',
             'data': {'object': {'id': 'cs', 'metadata': {'booking_id': 'not-a-uuid'}}}}
    with pytest.raises(ValidationError):
        process_event(event)
    assert Booking.objects.count() == 0


def test_expired_login_on_creator_list_answers_401_so_client_refreshes():
    assert APIClient().get('/api/sessions/?mine=true').status_code == 401


def test_price_below_stripe_minimum_is_rejected(creator_client, session):
    assert creator_client.patch(url(session), {'price_cents': 49}, format='json').status_code == 400
    assert creator_client.patch(url(session), {'price_cents': 50}, format='json').status_code == 200


def test_attendee_seat_count_is_not_inflated_by_visibility_rule(member_client, member, other, session):
    reserve(member, session.pk)
    reserve(other, session.pk)
    assert member_client.get(url(session)).data['seats_left'] == 0
