from django.core.management.base import BaseCommand
from django.core.management import call_command
from django.utils import timezone
from market.models import Booking
class Command(BaseCommand):
    help='Expire payment holds and remove expired token/session records. Schedule daily.'
    def handle(self,*args,**kwargs):
        n=Booking.objects.filter(status='pending',hold_until__lte=timezone.now()).update(status='expired')
        call_command('flushexpiredtokens'); call_command('clearsessions')
        self.stdout.write(f'Expired {n} holds.')
