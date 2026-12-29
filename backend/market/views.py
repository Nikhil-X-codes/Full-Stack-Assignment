import hashlib, io, json, re, secrets, time, uuid
from urllib.parse import urlencode
from django.conf import settings
from django.db import transaction, connection
from django.db.models import Count, Q
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from PIL import Image, UnidentifiedImageError
from rest_framework import generics, viewsets, status
from rest_framework.decorators import action, api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import NotAuthenticated, NotFound, PermissionDenied, ValidationError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
import requests
from botocore.exceptions import BotoCoreError, ClientError
from . import payments
from .models import User, Session, Booking
from .serializers import ProfileSerializer, SessionSerializer, BookingSerializer
from .auth import enforce_csrf, set_tokens
from .payments import ProviderUnavailable
from .services import reserve, occupied, expire_holds, recover_payment, settle, verify_checkout
from .storage import client

def require_creator(user):
    if user.role != 'creator': raise PermissionDenied('Creator role required.')

@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    with connection.cursor() as cursor: cursor.execute('SELECT 1')
    return Response({'status':'ok'})

@method_decorator(ensure_csrf_cookie, name='dispatch')
class AuthConfig(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    def get(self,request):
        return Response({'github_enabled':bool(settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET),
                         'payments_enabled':payments.enabled()})

class GithubStart(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = 'auth'
    def get(self,request):
        if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
            return HttpResponseRedirect(settings.APP_ORIGIN+'/?auth=not-configured')
        state = secrets.token_urlsafe(32)
        request.session['oauth_state'] = state
        request.session['oauth_created'] = time.time()
        request.session.set_expiry(600)
        params = urlencode({'client_id':settings.GITHUB_CLIENT_ID,'redirect_uri':settings.GITHUB_REDIRECT_URI,
                            'scope':'read:user','state':state})
        return HttpResponseRedirect('https://github.com/login/oauth/authorize?'+params)

class GithubCallback(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = 'auth'
    def get(self,request):
        expected = request.session.pop('oauth_state','')
        created = request.session.pop('oauth_created',0)
        supplied = request.query_params.get('state','')
        if not expected or not secrets.compare_digest(expected.encode(),supplied.encode()) or time.time()-created>600:
            return HttpResponseRedirect(settings.APP_ORIGIN+'/?auth=invalid-state')
        if request.query_params.get('error') or not request.query_params.get('code'):
            return HttpResponseRedirect(settings.APP_ORIGIN+'/?auth=denied')
        try:
            r = requests.post('https://github.com/login/oauth/access_token', timeout=10,
                headers={'Accept':'application/json'}, data={'client_id':settings.GITHUB_CLIENT_ID,
                'client_secret':settings.GITHUB_CLIENT_SECRET,'code':request.query_params['code'],
                'redirect_uri':settings.GITHUB_REDIRECT_URI})
            r.raise_for_status()
            token = r.json().get('access_token')
            if not token: raise ValueError('No token')
            profile = requests.get('https://api.github.com/user',timeout=10,
                headers={'Authorization':f'Bearer {token}','Accept':'application/vnd.github+json'})
            profile.raise_for_status()
            data=profile.json()
            gid=str(int(data['id']))
            user,_=User.objects.get_or_create(github_id=gid, defaults={
                'username':f'github_{gid}', 'display_name':str(data.get('name') or data.get('login','Member'))[:100]})
            if not user.is_active: raise ValueError('Inactive user')
            if user.has_usable_password():
                user.set_unusable_password(); user.save(update_fields=['password'])
        except (requests.RequestException,ValueError,KeyError,TypeError):
            return HttpResponseRedirect(settings.APP_ORIGIN+'/?auth=provider-error')
        request.session.flush()
        return set_tokens(HttpResponseRedirect(settings.APP_ORIGIN+'/dashboard'),RefreshToken.for_user(user))

class Refresh(generics.GenericAPIView):
    authentication_classes=[]
    permission_classes=[AllowAny]
    throttle_scope='auth'
    def post(self,request):
        enforce_csrf(request)
        try:
            token=RefreshToken(request.COOKIES.get('refresh',''))
            user=User.objects.get(pk=token['user_id'],is_active=True)
            token.blacklist()
        except (TokenError,User.DoesNotExist,KeyError):
            return Response({'detail':'Please sign in again.'},status=401)
        return set_tokens(Response({'detail':'Session refreshed.'}),RefreshToken.for_user(user))

class Logout(generics.GenericAPIView):
    authentication_classes=[]
    permission_classes=[AllowAny]
    throttle_scope='auth'
    def post(self,request):
        enforce_csrf(request)
        try: RefreshToken(request.COOKIES.get('refresh','')).blacklist()
        except TokenError: pass
        response=Response({'detail':'Signed out.'})
        response.delete_cookie('access',path='/api/')
        response.delete_cookie('refresh',path='/api/auth/')
        return response

class Profile(generics.RetrieveUpdateAPIView):
    serializer_class=ProfileSerializer
    throttle_scope='write'
    def get_object(self): return self.request.user

class BecomeCreator(generics.GenericAPIView):
    throttle_scope='write'
    def post(self,request):
        # An open marketplace: users explicitly opt in to publishing. No admin rights granted.
        request.user.role='creator'; request.user.save(update_fields=['role'])
        return Response(ProfileSerializer(request.user).data)

class SessionViewSet(viewsets.ModelViewSet):
    serializer_class=SessionSerializer
    http_method_names=['get','post','patch','delete','head','options']
    throttle_scope='write'
    def get_permissions(self):
        return [AllowAny()] if self.action in ('list','retrieve') else [IsAuthenticated()]
    def get_queryset(self):
        qs=Session.objects.select_related('creator').annotate(occupied=Count('bookings',filter=
            Q(bookings__status='confirmed')|Q(bookings__status='pending',bookings__hold_until__gt=timezone.now()))).order_by('starts_at','id')
        user=self.request.user
        if self.action in ('partial_update','destroy'):
            require_creator(user)
            return qs.filter(creator=user)
        if self.request.query_params.get('mine')=='true':
            if not user.is_authenticated: raise NotAuthenticated()
            require_creator(user)
            return qs.filter(creator=user)
        visible=Q(published=True)
        if self.action=='retrieve' and user.is_authenticated:
            # Owners can preview drafts; attendees keep access to sessions they booked.
            visible|=Q(creator=user)|Q(pk__in=Booking.objects.filter(user=user).values('session_id'))
        qs=qs.filter(visible)
        if self.action=='list':
            qs=qs.filter(starts_at__gt=timezone.now())
            category=self.request.query_params.get('category')
            search=self.request.query_params.get('search','')[:100]
            if category: qs=qs.filter(category=category)
            if search: qs=qs.filter(Q(title__icontains=search)|Q(description__icontains=search))
        return qs
    def perform_create(self,serializer):
        require_creator(self.request.user)
        serializer.save(creator=self.request.user)
    @transaction.atomic
    def perform_update(self,serializer):
        session=Session.objects.select_for_update().get(pk=serializer.instance.pk)
        expire_holds(session)
        count=occupied(session)
        if serializer.validated_data.get('capacity',session.capacity)<count:
            raise ValidationError({'capacity':'Cannot reduce below reserved seats.'})
        if count:
            protected=('starts_at','duration_minutes','price_paise')
            if any(k in serializer.validated_data and serializer.validated_data[k]!=getattr(session,k) for k in protected):
                raise ValidationError('Time, duration and price cannot change while bookings are active.')
        serializer.instance=session
        serializer.save()
    @transaction.atomic
    def perform_destroy(self,instance):
        session=Session.objects.select_for_update().get(pk=instance.pk)
        if session.bookings.exists():
            raise ValidationError('Sessions with booking history cannot be deleted. Unpublish the session instead.')
        session.delete()
    @action(detail=True,methods=['post'],permission_classes=[IsAuthenticated],throttle_scope='booking')
    def book(self,request,pk=None):
        session=self.get_object()
        recover_payment(request.user,session.pk)
        booking=reserve(request.user,session.pk)
        checkout=None
        if booking.status=='pending':
            checkout={'key':settings.RAZORPAY_KEY_ID,'order_id':booking.order_id,'amount':booking.amount_paise,
                      'currency':payments.CURRENCY,'description':session.title,'name':request.user.display_name,
                      'expires_at':booking.hold_until}
        return Response({'booking':BookingSerializer(booking).data,'checkout':checkout},status=200)

class MyBookings(generics.ListAPIView):
    serializer_class=BookingSerializer
    def get_queryset(self):
        qs=Booking.objects.filter(user=self.request.user).select_related('session__creator')
        active=Q(session__starts_at__gt=timezone.now()) & (Q(status='confirmed')|Q(status='pending',hold_until__gt=timezone.now()))
        period=self.request.query_params.get('period')
        if period=='active': qs=qs.filter(active)
        if period=='past': qs=qs.exclude(active)
        return qs

class CreatorBookings(generics.ListAPIView):
    def get_queryset(self):
        require_creator(self.request.user)
        qs=Booking.objects.filter(session__creator=self.request.user).select_related('user','session')
        return qs
    def list(self,request,*args,**kwargs):
        page=self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response([{'id':str(b.pk),'attendee':b.user.display_name,
            'session_title':b.session.title,'status':'expired' if b.status=='pending' and b.hold_until<=timezone.now() else b.status,
            'amount_paise':b.amount_paise} for b in page])

class Upload(generics.GenericAPIView):
    throttle_scope='upload'
    def post(self,request):
        file=request.FILES.get('file')
        if not file or file.size>5*1024*1024:
            raise ValidationError('Provide a JPEG/PNG/WebP image up to 5 MB.')
        try:
            Image.MAX_IMAGE_PIXELS=20_000_000
            image=Image.open(file)
            if image.format not in ('JPEG','PNG','WEBP') or image.width*image.height>20_000_000:
                raise ValueError('Unsupported image')
            image.load()
            image.thumbnail((1600,1600))
            output=io.BytesIO()
            image.convert('RGB').save(output,format='JPEG',quality=85)
        except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):
            raise ValidationError('Invalid image. Use JPEG, PNG or WebP below 20 megapixels.')
        key=f'users/{request.user.pk}/{uuid.uuid4()}.jpg'
        try:
            client().put_object(Bucket=settings.S3_BUCKET,Key=key,Body=output.getvalue(),ContentType='image/jpeg')
        except (BotoCoreError,ClientError):
            raise ProviderUnavailable('Image storage is unavailable. Please retry.')
        return Response({'key':key},status=201)

class VerifyPayment(generics.GenericAPIView):
    throttle_scope='booking'
    def post(self,request):
        fields=[request.data.get(k) for k in ('razorpay_order_id','razorpay_payment_id','razorpay_signature')]
        if not all(isinstance(f,str) and re.fullmatch(r'\w{1,255}',f,re.ASCII) for f in fields):
            raise ValidationError('Incomplete payment details.')
        return Response(BookingSerializer(verify_checkout(request.user,*fields)).data)

class RazorpayWebhook(generics.GenericAPIView):
    """Backup for browsers that close before confirming. Needs a public URL, so optional locally."""
    authentication_classes=[]
    permission_classes=[AllowAny]
    def post(self,request):
        if not settings.RAZORPAY_WEBHOOK_SECRET:
            return Response({'detail':'Webhook not configured.'},status=503)
        body=request.body
        if not payments.webhook_signature_valid(body,request.headers.get('X-Razorpay-Signature','')):
            return Response({'detail':'Invalid webhook signature.'},status=400)
        try:
            event=json.loads(body)
            if event.get('event') not in ('payment.captured','order.paid'):
                return Response({'received':True})
            payment=event['payload']['payment']['entity']
            order_id=payment['order_id']
        except (ValueError,KeyError,TypeError,AttributeError):
            return Response({'detail':'Unexpected webhook payload.'},status=400)
        try:
            settle(order_id,payment,request.headers.get('X-Razorpay-Event-Id') or hashlib.sha256(body).hexdigest())
        except NotFound:
            pass # The account may take payments for other applications.
        return Response({'received':True})
