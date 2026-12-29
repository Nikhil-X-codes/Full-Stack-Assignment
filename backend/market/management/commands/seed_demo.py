from datetime import timedelta
from django.utils import timezone
from django.core.management.base import BaseCommand
from market.models import User,Session
class Command(BaseCommand):
    help='Idempotent sample catalog. No demo login/password or auth bypass.'
    def handle(self,*args,**kwargs):
        creator,created=User.objects.get_or_create(username='sample-guide',defaults={'display_name':'Ahoum Studio','role':'creator','is_active':False})
        if created:
            creator.set_unusable_password(); creator.save()
        samples=[('Morning Stillness','meditation','A gentle guided practice to pause, settle and reconnect.',0),
            ('Flow & Restore','yoga','A slow yoga flow with accessible movement and a restful finish.',0),
            ('The Breath Reset','breathwork','Learn mindful breathing with a grounded, welcoming guide.',49900),
            ('Mindful Evening','wellness','Make space for reflection and a calmer evening routine.',0)]
        for i,(title,category,description,price) in enumerate(samples):
            Session.objects.get_or_create(creator=creator,title=title,defaults={'category':category,
                'description':description,'starts_at':timezone.now()+timedelta(days=i+2),
                'duration_minutes':45+i*15,'capacity':12,'price_paise':price})
        self.stdout.write('Sample catalog ready (no demo accounts enabled).')
