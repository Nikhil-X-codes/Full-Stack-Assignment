import os
from pathlib import Path
from datetime import timedelta
BASE_DIR = Path(__file__).resolve().parent.parent
TESTING = os.getenv('TESTING') == 'true'
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'test-only-secret-key-at-least-32-chars' if TESTING else '')
if not SECRET_KEY:
    raise RuntimeError('Set DJANGO_SECRET_KEY; see .env.example')
DEBUG = os.getenv('DJANGO_DEBUG', 'false') == 'true'
ALLOWED_HOSTS = os.getenv('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,backend,testserver').split(',')
INSTALLED_APPS = ['django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions',
                  'rest_framework', 'rest_framework_simplejwt.token_blacklist', 'market']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'django.contrib.sessions.middleware.SessionMiddleware',
              'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware',
              'django.contrib.auth.middleware.AuthenticationMiddleware']
ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'
AUTH_USER_MODEL = 'market.User'
DATABASES = {'default': {'ENGINE':'django.db.backends.postgresql', 'NAME':os.getenv('POSTGRES_DB','ahoum'),
    'USER':os.getenv('POSTGRES_USER','ahoum'), 'PASSWORD':os.getenv('POSTGRES_PASSWORD',''),
    'HOST':os.getenv('POSTGRES_HOST','localhost'), 'PORT':os.getenv('POSTGRES_PORT','5432')}}
if TESTING and not os.getenv('POSTGRES_HOST'):
    DATABASES = {'default': {'ENGINE':'django.db.backends.sqlite3', 'NAME':BASE_DIR/'test.sqlite3'}}
CACHES = {'default': {'BACKEND':'django_redis.cache.RedisCache',
    'LOCATION':os.getenv('REDIS_URL','redis://localhost:6379/0'), 'OPTIONS':{'CLIENT_CLASS':'django_redis.client.DefaultClient'}}}
if TESTING:
    CACHES = {'default': {'BACKEND':'django.core.cache.backends.locmem.LocMemCache'}}
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES':['market.auth.CookieJWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES':['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_PAGINATION_CLASS':'rest_framework.pagination.PageNumberPagination', 'PAGE_SIZE':12,
    'DEFAULT_THROTTLE_CLASSES':['market.throttle.SensitiveThrottle'],
    'EXCEPTION_HANDLER':'market.errors.exception_handler',
}
SIMPLE_JWT = {'ACCESS_TOKEN_LIFETIME':timedelta(minutes=15), 'REFRESH_TOKEN_LIFETIME':timedelta(days=7),
              'ROTATE_REFRESH_TOKENS':True, 'BLACKLIST_AFTER_ROTATION':True,
              'ISSUER':'ahoum-marketplace', 'ALGORITHM':'HS256'}
APP_ORIGIN = os.getenv('APP_ORIGIN','http://localhost:8080').rstrip('/')
COOKIE_SECURE = os.getenv('COOKIE_SECURE','false') == 'true'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = COOKIE_SECURE
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SECURE = COOKIE_SECURE
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_TRUSTED_ORIGINS = [APP_ORIGIN]
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
USE_TZ = True
TIME_ZONE = 'UTC'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
GITHUB_CLIENT_ID = os.getenv('GITHUB_CLIENT_ID','')
GITHUB_CLIENT_SECRET = os.getenv('GITHUB_CLIENT_SECRET','')
GITHUB_REDIRECT_URI = os.getenv('GITHUB_REDIRECT_URI',APP_ORIGIN+'/api/auth/github/callback/')
RAZORPAY_KEY_ID = os.getenv('RAZORPAY_KEY_ID','')
RAZORPAY_KEY_SECRET = os.getenv('RAZORPAY_KEY_SECRET','')
RAZORPAY_WEBHOOK_SECRET = os.getenv('RAZORPAY_WEBHOOK_SECRET','')
S3_ENDPOINT = os.getenv('S3_ENDPOINT','http://localhost:9000')
S3_PUBLIC_ENDPOINT = os.getenv('S3_PUBLIC_ENDPOINT', APP_ORIGIN)
S3_ACCESS_KEY = os.getenv('S3_ACCESS_KEY','ahoum-local')
S3_SECRET_KEY = os.getenv('S3_SECRET_KEY','local-minio-change-me')
S3_BUCKET = os.getenv('S3_BUCKET','ahoum-images')
