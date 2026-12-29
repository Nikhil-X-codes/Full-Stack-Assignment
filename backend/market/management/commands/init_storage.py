import time
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from botocore.exceptions import ClientError, BotoCoreError
from market.storage import client
class Command(BaseCommand):
    help='Create a private image bucket with bounded retries.'
    def handle(self,*args,**kwargs):
        for attempt in range(15):
            try:
                s3=client()
                try: s3.head_bucket(Bucket=settings.S3_BUCKET)
                except ClientError as exc:
                    code=str(exc.response['Error']['Code'])
                    if code not in ('404','NoSuchBucket','NotFound'): raise
                    s3.create_bucket(Bucket=settings.S3_BUCKET)
                self.stdout.write('Private storage ready.')
                return
            except (ClientError,BotoCoreError) as exc:
                if attempt==14: raise CommandError('Storage initialization failed.') from exc
                time.sleep(2)
