from django.conf import settings
import boto3
from botocore.config import Config

def client(public=False):
    return boto3.client('s3', endpoint_url=settings.S3_PUBLIC_ENDPOINT if public else settings.S3_ENDPOINT,
        aws_access_key_id=settings.S3_ACCESS_KEY, aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name='us-east-1', config=Config(signature_version='s3v4', s3={'addressing_style':'path'}))

def image_url(key):
    if not key:
        return ''
    return client(public=True).generate_presigned_url('get_object', Params={'Bucket':settings.S3_BUCKET,'Key':key}, ExpiresIn=3600)
