import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q

class User(AbstractUser):
    github_id = models.CharField(max_length=32, unique=True, null=True, blank=True)
    display_name = models.CharField(max_length=100, blank=True)
    avatar_key = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=10, choices=[('user','User'),('creator','Creator')], default='user')

class Session(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    creator = models.ForeignKey(User, on_delete=models.PROTECT, related_name='sessions')
    title = models.CharField(max_length=160)
    description = models.TextField(max_length=5000)
    category = models.CharField(max_length=30, choices=[('meditation','Meditation'),('yoga','Yoga'),('breathwork','Breathwork'),('wellness','Wellness')])
    starts_at = models.DateTimeField(db_index=True)
    duration_minutes = models.PositiveIntegerField(default=60)
    capacity = models.PositiveIntegerField(default=10)
    price_paise = models.PositiveIntegerField(default=0)
    image_key = models.CharField(max_length=255, blank=True)
    published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['starts_at','id']
        constraints = [models.CheckConstraint(condition=Q(capacity__gte=1), name='capacity_positive'),
                       models.CheckConstraint(condition=Q(duration_minutes__gte=1), name='duration_positive')]

class Booking(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='bookings')
    session = models.ForeignKey(Session, on_delete=models.PROTECT, related_name='bookings')
    status = models.CharField(max_length=15, choices=[('pending','Pending payment'),('confirmed','Confirmed'),('cancelled','Cancelled'),('expired','Expired')])
    amount_paise = models.PositiveIntegerField(default=0)
    hold_until = models.DateTimeField(null=True)
    order_id = models.CharField(max_length=255, blank=True, db_index=True)
    payment_id = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['user','session'], condition=Q(status__in=['pending','confirmed']), name='one_active_booking')]

class PaymentEvent(models.Model):
    event_id = models.CharField(max_length=255, primary_key=True)
    created_at = models.DateTimeField(auto_now_add=True)
