from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError as InvalidValue
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.exceptions import APIException
import stripe
stripe.default_http_client = stripe.RequestsClient(timeout=10)
stripe.max_network_retries = 1
from .models import Session, Booking, StripeEvent

class ProviderUnavailable(APIException):
    status_code = 503
    default_detail = 'Payment provider unavailable. Please retry shortly.'

def active_filter():
    return Q(status='confirmed') | Q(status='pending', hold_until__gt=timezone.now())

def occupied(session):
    return session.bookings.filter(active_filter()).count()

def expire_holds(session):
    session.bookings.filter(status='pending', hold_until__lte=timezone.now()).update(status='expired')

@transaction.atomic
def reserve(user, session_id):
    session = Session.objects.select_for_update().get(pk=session_id)
    if not session.published or session.starts_at <= timezone.now():
        raise ValidationError('This session is not available for booking.')
    if session.creator_id == user.pk:
        raise PermissionDenied('You cannot book your own session.')
    expire_holds(session)
    old = session.bookings.filter(user=user).filter(active_filter()).first()
    if old:
        if old.status == 'confirmed': return old, None
        if old.checkout_id:
            try:
                checkout = stripe.checkout.Session.retrieve(old.checkout_id, api_key=settings.STRIPE_SECRET_KEY)
                return old, checkout.url
            except stripe.StripeError as exc:
                raise ProviderUnavailable() from exc
        raise ValidationError('Booking in progress. Please retry.')
    if occupied(session) >= session.capacity:
        raise ValidationError('This session is full.')
    if session.price_cents and not settings.STRIPE_SECRET_KEY.startswith('sk_test_'):
        raise ProviderUnavailable('Stripe test mode has not been configured. Free sessions remain available.')
    booking = Booking.objects.create(user=user, session=session, amount_cents=session.price_cents,
        status='pending' if session.price_cents else 'confirmed',
        hold_until=timezone.now()+timedelta(minutes=31) if session.price_cents else None)
    if not session.price_cents: return booking, None
    try:
        checkout = stripe.checkout.Session.create(api_key=settings.STRIPE_SECRET_KEY,
            idempotency_key=f'booking-{booking.pk}', mode='payment', payment_method_types=['card'],
            line_items=[{'price_data':{'currency':'usd','unit_amount':booking.amount_cents,
                'product_data':{'name':session.title}},'quantity':1}],
            client_reference_id=str(booking.pk), metadata={'booking_id':str(booking.pk)},
            expires_at=int((timezone.now()+timedelta(minutes=30)).timestamp()),
            success_url=settings.APP_ORIGIN+'/dashboard?payment=success',
            cancel_url=settings.APP_ORIGIN+'/dashboard?payment=cancelled')
    except stripe.StripeError as exc:
        raise ProviderUnavailable() from exc
    booking.checkout_id = checkout.id
    booking.save(update_fields=['checkout_id'])
    return booking, checkout.url

@transaction.atomic
def process_event(event):
    kind = event['type']
    if kind not in ('checkout.session.completed','checkout.session.expired'):
        return
    data = event['data']['object']
    bid = data.get('metadata',{}).get('booking_id')
    if not bid: return
    # Lock session first everywhere to maintain a consistent lock order.
    try: initial = Booking.objects.only('session_id').get(pk=bid)
    except (Booking.DoesNotExist, InvalidValue, ValueError): raise ValidationError('Unknown booking.')
    session = Session.objects.select_for_update().get(pk=initial.session_id)
    booking = Booking.objects.select_for_update().get(pk=bid)
    if StripeEvent.objects.filter(pk=event['id']).exists(): return
    if data['id'] != booking.checkout_id:
        raise ValidationError('Checkout does not match booking.')
    if kind == 'checkout.session.expired':
        if booking.status == 'pending':
            booking.status='expired'; booking.save(update_fields=['status'])
    elif data.get('payment_status') == 'paid':
        if data.get('amount_total') != booking.amount_cents or data.get('currency') != 'usd':
            raise ValidationError('Payment amount or currency mismatch.')
        if booking.status != 'confirmed':
            # Late webhooks can arrive after inventory was reused. Refund instead of overselling.
            others = session.bookings.exclude(pk=booking.pk).filter(active_filter()).count()
            if others >= session.capacity or session.starts_at <= timezone.now():
                try:
                    stripe.Refund.create(payment_intent=data['payment_intent'], api_key=settings.STRIPE_SECRET_KEY,
                        idempotency_key=f'capacity-refund-{booking.pk}')
                except stripe.StripeError as exc: raise ProviderUnavailable() from exc
                booking.status='cancelled'
            else: booking.status='confirmed'
            booking.save(update_fields=['status'])
    StripeEvent.objects.create(event_id=event['id'])
