from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from . import payments
from .models import Booking, PaymentEvent, Session

HOLD = timedelta(minutes=30)


def active_filter():
    return Q(status='confirmed') | Q(status='pending', hold_until__gt=timezone.now())


def occupied(session):
    return session.bookings.filter(active_filter()).count()


def expire_holds(session):
    session.bookings.filter(status='pending', hold_until__lte=timezone.now()).update(status='expired')


@transaction.atomic
def reserve(user, session_id):
    """Confirm a free place, or hold a paid one with a Razorpay order attached."""
    session = Session.objects.select_for_update().get(pk=session_id)
    if not session.published or session.starts_at <= timezone.now():
        raise ValidationError('This session is not available for booking.')
    if session.creator_id == user.pk:
        raise PermissionDenied('You cannot book your own session.')
    expire_holds(session)
    existing = session.bookings.filter(user=user).filter(active_filter()).first()
    if existing:
        return existing
    if occupied(session) >= session.capacity:
        raise ValidationError('This session is full.')
    paid = session.price_paise > 0
    booking = Booking.objects.create(
        user=user, session=session, amount_paise=session.price_paise,
        status='pending' if paid else 'confirmed',
        hold_until=timezone.now() + HOLD if paid else None)
    if paid:
        # A provider failure rolls the reservation back; an unpaid order is harmless.
        booking.order_id = payments.create_order(booking)['id']
        booking.save(update_fields=['order_id'])
    return booking


@transaction.atomic
def settle(order_id, payment, event_id=None):
    """Apply a captured payment exactly once, whichever of the browser or webhook arrives first."""
    initial = Booking.objects.only('session_id').filter(order_id=order_id).first() if order_id else None
    if not initial:
        raise NotFound('Unknown payment order.')
    # Lock session first everywhere to maintain a consistent lock order.
    session = Session.objects.select_for_update().get(pk=initial.session_id)
    if event_id:
        _, new = PaymentEvent.objects.get_or_create(event_id=event_id)
        if not new:
            return Booking.objects.get(pk=initial.pk)
    expire_holds(session)
    booking = Booking.objects.select_for_update().get(pk=initial.pk)
    if payment.get('order_id') != booking.order_id:
        raise ValidationError('Payment does not match this booking.')
    if payment.get('amount') != booking.amount_paise or payment.get('currency') != payments.CURRENCY:
        raise ValidationError('Payment amount or currency mismatch.')
    if payment.get('status') != 'captured' or payment.get('amount_refunded'):
        raise ValidationError('Payment is not complete.')
    if booking.payment_id:
        return booking  # Already confirmed or refunded.
    # A late payment can arrive after the hold lapsed: refund rather than oversell or double-book.
    others = session.bookings.exclude(pk=booking.pk).filter(active_filter())
    unavailable = (others.count() >= session.capacity or others.filter(user=booking.user_id).exists()
                   or session.starts_at <= timezone.now())
    if unavailable:
        payments.refund(payment['id'], booking)
    booking.status = 'cancelled' if unavailable else 'confirmed'
    booking.payment_id = payment['id']
    booking.save(update_fields=['status', 'payment_id'])
    return booking


def verify_checkout(user, order_id, payment_id, signature):
    """Confirm the result returned by the browser. Only the signed, re-fetched payment is trusted."""
    booking = Booking.objects.filter(user=user, order_id=order_id).first() if order_id else None
    if not booking:
        raise NotFound('Unknown payment order.')
    if not payments.checkout_signature_valid(booking.order_id, payment_id, signature):
        raise ValidationError('Payment signature could not be verified.')
    if booking.payment_id == payment_id:
        return booking
    return settle(booking.order_id, payments.capture(payments.fetch_payment(payment_id)))


def recover_payment(user, session_id):
    """Pick up a payment that succeeded while the browser closed before confirming it."""
    booking = (Booking.objects.filter(user=user, session_id=session_id, payment_id='', status__in=['pending', 'expired'])
               .exclude(order_id='').order_by('-created_at').first())
    if not booking:
        return
    for payment in payments.order_payments(booking.order_id):
        if payment.get('status') in ('authorized', 'captured') and not payment.get('amount_refunded'):
            settle(booking.order_id, payments.capture(payment))
            return
