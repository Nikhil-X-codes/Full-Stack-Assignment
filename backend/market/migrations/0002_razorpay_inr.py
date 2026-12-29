"""Payments move from Stripe (US cents) to Razorpay (paise)."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('market', '0001_initial')]
    operations = [
        migrations.RenameField('session', 'price_cents', 'price_paise'),
        migrations.RenameField('booking', 'amount_cents', 'amount_paise'),
        migrations.RenameField('booking', 'checkout_id', 'order_id'),
        migrations.AddField('booking', 'payment_id', models.CharField(blank=True, default='', max_length=255)),
        migrations.RenameModel('StripeEvent', 'PaymentEvent'),
    ]
