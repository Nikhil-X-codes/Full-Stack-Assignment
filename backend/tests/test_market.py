from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import Mock,patch
import io
import pytest
from django.conf import settings
from django.db import connection,close_old_connections
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.exceptions import ValidationError
from market.models import User,Booking,Session,StripeEvent
from market.services import reserve,process_event
from PIL import Image

pytestmark=pytest.mark.django_db

def endpoint(s): return f'/api/sessions/{s.pk}/'

def test_public_catalog(session):
    r=APIClient().get('/api/sessions/')
    assert r.status_code==200 and r.data['count']==1
    assert r.data['results'][0]['seats_left']==2

def test_catalog_hides_drafts_and_past(session):
    session.published=False;session.save()
    assert APIClient().get('/api/sessions/').data['count']==0
    session.published=True;session.starts_at=timezone.now()-timedelta(days=1);session.save()
    assert APIClient().get('/api/sessions/').data['count']==0

def test_catalog_search_and_category(session):
    c=APIClient()
    assert c.get('/api/sessions/?search=Calm&category=meditation').data['count']==1
    assert c.get('/api/sessions/?category=yoga').data['count']==0

def test_guest_cannot_book(session):
    assert APIClient().post(endpoint(session)+'book/').status_code==401

def test_user_cannot_publish(member_client):
    r=member_client.post('/api/sessions/',{'title':'Test','description':'abc','category':'yoga',
        'starts_at':(timezone.now()+timedelta(days=2)).isoformat(),'capacity':2},format='json')
    assert r.status_code==403

def test_creator_crud(creator_client,session):
    r=creator_client.patch(endpoint(session),{'title':'New title'},format='json')
    assert r.status_code==200
    assert creator_client.delete(endpoint(session)).status_code==204

def test_creator_can_create(creator_client):
    r=creator_client.post('/api/sessions/',{'title':'New','description':'Practice','category':'yoga',
        'starts_at':(timezone.now()+timedelta(days=2)).isoformat(),'capacity':10},format='json')
    assert r.status_code==201

def test_other_creator_cannot_edit(other,session):
    c=APIClient();c.force_authenticate(other)
    assert c.patch(endpoint(session),{'title':'stolen'},format='json').status_code==404
    assert c.delete(endpoint(session)).status_code==404

def test_role_change_is_explicit(member_client,member):
    member_client.patch('/api/profile/',{'role':'creator'},format='json')
    member.refresh_from_db();assert member.role=='user'
    assert member_client.post('/api/profile/become-creator/').status_code==200
    member.refresh_from_db();assert member.role=='creator'

def test_profile_cannot_reference_other_upload(member_client):
    assert member_client.patch('/api/profile/',{'avatar_key':'users/999/x.jpg'},format='json').status_code==400

def test_session_cannot_reference_other_upload(creator_client,session):
    assert creator_client.patch(endpoint(session),{'image_key':'users/999/x.jpg'},format='json').status_code==400

def test_free_booking_idempotent(member_client,session):
    r=member_client.post(endpoint(session)+'book/')
    assert r.status_code==200 and r.data['booking']['status']=='confirmed'
    assert r.data['checkout_url'] is None
    assert member_client.post(endpoint(session)+'book/').status_code==200
    assert Booking.objects.count()==1

def test_no_self_booking(creator_client,session):
    assert creator_client.post(endpoint(session)+'book/').status_code==403

def test_full_session(member,other,session):
    session.capacity=1;session.save()
    reserve(member,session.pk)
    with pytest.raises(ValidationError): reserve(other,session.pk)

def test_expired_hold_releases_seat(member,other,session):
    session.capacity=1;session.save()
    Booking.objects.create(user=other,session=session,status='pending',hold_until=timezone.now()-timedelta(seconds=1))
    b,_=reserve(member,session.pk)
    assert b.status=='confirmed'
    assert Booking.objects.get(user=other).status=='expired'

def test_capacity_cannot_shrink_below_bookings(member,other,session,creator_client):
    reserve(member,session.pk);reserve(other,session.pk)
    assert creator_client.patch(endpoint(session),{'capacity':1},format='json').status_code==400

def test_booked_price_and_time_locked(member,session,creator_client):
    reserve(member,session.pk)
    assert creator_client.patch(endpoint(session),{'price_cents':100},format='json').status_code==400
    assert creator_client.patch(endpoint(session),{'starts_at':(timezone.now()+timedelta(days=4)).isoformat()},format='json').status_code==400

def test_booking_history_prevents_delete(member,session,creator_client):
    reserve(member,session.pk)
    assert creator_client.delete(endpoint(session)).status_code==400
    assert creator_client.patch(endpoint(session),{'published':False},format='json').status_code==200

def test_private_dashboards(member,other,member_client,session):
    reserve(other,session.pk)
    assert member_client.get('/api/bookings/').data['count']==0
    assert member_client.get('/api/creator/bookings/').status_code==403
    assert member_client.get('/api/sessions/?mine=true').status_code==403

def test_creator_booking_overview(member,session,creator_client,other):
    reserve(member,session.pk)
    assert creator_client.get('/api/creator/bookings/').data['count']==1
    c=APIClient();c.force_authenticate(other)
    assert c.get('/api/creator/bookings/').data['count']==0

def test_negative_price_rejected(session,creator_client):
    assert creator_client.patch(endpoint(session),{'price_cents':-1},format='json').status_code==400

def test_paid_booking_requires_test_config(session,member_client,settings):
    settings.STRIPE_SECRET_KEY=''
    session.price_cents=100;session.save()
    assert member_client.post(endpoint(session)+'book/').status_code==503
    assert Booking.objects.count()==0

@patch('market.services.stripe.checkout.Session.create')
def test_stripe_checkout(mock,session,member,settings):
    settings.STRIPE_SECRET_KEY='sk_test_fake';session.price_cents=1500;session.save()
    mock.return_value=Mock(id='cs_test_1',url='https://checkout.stripe.com/test')
    b,url=reserve(member,session.pk)
    assert b.status=='pending' and b.amount_cents==1500 and b.checkout_id=='cs_test_1'
    assert url=='https://checkout.stripe.com/test'
    assert mock.call_args.kwargs['line_items'][0]['price_data']['unit_amount']==1500

def event_for(b,kind='checkout.session.completed',**extra):
    obj={'id':b.checkout_id,'metadata':{'booking_id':str(b.pk)},'payment_status':'paid',
         'amount_total':b.amount_cents,'currency':'usd','payment_intent':'pi_test',**extra}
    return {'id':'evt_test','type':kind,'data':{'object':obj}}

def pending(member,session):
    return Booking.objects.create(user=member,session=session,status='pending',amount_cents=1500,
        checkout_id='cs_test',hold_until=timezone.now()+timedelta(minutes=31))

def test_webhook_fulfills_once(member,session):
    b=pending(member,session);event=event_for(b)
    process_event(event);process_event(event)
    b.refresh_from_db();assert b.status=='confirmed' and StripeEvent.objects.count()==1

def test_unpaid_does_not_confirm(member,session):
    b=pending(member,session);process_event(event_for(b,payment_status='unpaid'))
    b.refresh_from_db();assert b.status=='pending'

def test_webhook_amount_mismatch(member,session):
    b=pending(member,session)
    with pytest.raises(ValidationError):process_event(event_for(b,amount_total=1))
    b.refresh_from_db();assert b.status=='pending' and StripeEvent.objects.count()==0

def test_checkout_expiration(member,session):
    b=pending(member,session);process_event(event_for(b,kind='checkout.session.expired'))
    b.refresh_from_db();assert b.status=='expired'

@patch('market.services.stripe.Refund.create')
def test_late_payment_refunded_when_full(refund,member,other,session):
    session.capacity=1;session.save();b=pending(member,session)
    b.hold_until=timezone.now()-timedelta(minutes=1);b.save()
    reserve(other,session.pk)
    process_event(event_for(b));process_event(event_for(b))
    b.refresh_from_db();assert b.status=='cancelled';refund.assert_called_once()

def test_webhook_requires_valid_signature(settings):
    settings.STRIPE_WEBHOOK_SECRET='whsec_fake'
    assert APIClient().post('/api/payments/webhook/',{},format='json').status_code==400

def test_cookie_auth_enforces_csrf(member):
    c=APIClient(enforce_csrf_checks=True)
    refresh=RefreshToken.for_user(member)
    c.cookies['access']=str(refresh.access_token)
    assert c.get('/api/profile/').status_code==200
    assert c.patch('/api/profile/',{'display_name':'bad'},format='json').status_code==403
    c.get('/api/auth/config/');csrf=c.cookies['csrftoken'].value
    assert c.patch('/api/profile/',{'display_name':'Good'},format='json',HTTP_X_CSRFTOKEN=csrf).status_code==200

def test_refresh_rotates_and_blacklists(member):
    c=APIClient(enforce_csrf_checks=True);c.get('/api/auth/config/');csrf=c.cookies['csrftoken'].value
    old=str(RefreshToken.for_user(member));c.cookies['refresh']=old
    assert c.post('/api/auth/refresh/',HTTP_X_CSRFTOKEN=csrf).status_code==200
    c.cookies['refresh']=old
    assert c.post('/api/auth/refresh/',HTTP_X_CSRFTOKEN=csrf).status_code==401

def test_logout_csrf_and_revoke(member):
    c=APIClient(enforce_csrf_checks=True);c.cookies['refresh']=str(RefreshToken.for_user(member))
    assert c.post('/api/auth/logout/').status_code==403
    c.get('/api/auth/config/');csrf=c.cookies['csrftoken'].value
    assert c.post('/api/auth/logout/',HTTP_X_CSRFTOKEN=csrf).status_code==200

def test_oauth_rejects_invalid_state():
    c=APIClient();r=c.get('/api/auth/github/callback/?state=bad&code=fake')
    assert r.status_code==302 and 'invalid-state' in r.url

@patch('market.views.requests.get')
@patch('market.views.requests.post')
def test_oauth_issues_httponly_cookies(post,get,settings):
    settings.GITHUB_CLIENT_ID='client';settings.GITHUB_CLIENT_SECRET='secret'
    post.return_value.json.return_value={'access_token':'github-token'}
    get.return_value.json.return_value={'id':123,'name':'Nikhil','login':'nikhil'}
    c=APIClient();r=c.get('/api/auth/github/start/');state=c.session['oauth_state']
    r=c.get('/api/auth/github/callback/',{'state':state,'code':'test'})
    assert r.status_code==302 and r.cookies['access']['httponly'] and r.cookies['refresh']['httponly']
    assert User.objects.get(github_id='123').role=='user'
    assert not User.objects.get(github_id='123').has_usable_password()
    assert 'invalid-state' in c.get('/api/auth/github/callback/',{'state':state,'code':'test'}).url

def test_rate_limit_upload(member_client):
    for _ in range(10): assert member_client.post('/api/uploads/').status_code==400
    assert member_client.post('/api/uploads/').status_code==429

def test_upload_rejects_fake_image(member_client):
    f=SimpleUploadedFile('fake.jpg',b'not-an-image',content_type='image/jpeg')
    assert member_client.post('/api/uploads/',{'file':f},format='multipart').status_code==400

@patch('market.views.client')
def test_upload_reencodes_and_stores_private(mock,member_client,member):
    output=io.BytesIO();Image.new('RGB',(10,10),'red').save(output,format='PNG')
    f=SimpleUploadedFile('x.png',output.getvalue(),content_type='image/png')
    r=member_client.post('/api/uploads/',{'file':f},format='multipart')
    assert r.status_code==201 and r.data['key'].startswith(f'users/{member.pk}/')
    args=mock.return_value.put_object.call_args.kwargs
    assert args['ContentType']=='image/jpeg' and args['Body'].startswith(b'\xff\xd8')

@pytest.mark.django_db(transaction=True)
def test_postgres_concurrent_last_seat(creator):
    if connection.vendor!='postgresql':pytest.skip('Requires PostgreSQL row locks; run in Docker/CI.')
    s=Session.objects.create(creator=creator,title='Last seat',description='x',category='yoga',
        starts_at=timezone.now()+timedelta(days=2),capacity=1)
    users=[User.objects.create_user(username=f'racer{i}') for i in range(2)]
    def work(uid):
        close_old_connections()
        try:
            reserve(User.objects.get(pk=uid),s.pk);return 'ok'
        except ValidationError:return 'full'
        finally:close_old_connections()
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(work,[u.pk for u in users]))
    assert sorted(results)==['full','ok']
    assert Booking.objects.filter(session=s,status='confirmed').count()==1


def test_booking_period_filter(member_client,member,session):
    reserve(member,session.pk)
    assert member_client.get('/api/bookings/?period=active').data['count']==1
    assert member_client.get('/api/bookings/?period=past').data['count']==0
    session.starts_at=timezone.now()-timedelta(days=1);session.save()
    assert member_client.get('/api/bookings/?period=active').data['count']==0
    assert member_client.get('/api/bookings/?period=past').data['count']==1

def test_signed_webhook_endpoint(member,session,settings):
    import json,hmac,hashlib,time
    settings.STRIPE_WEBHOOK_SECRET='whsec_test'
    b=pending(member,session);event=event_for(b);event['livemode']=False
    event['object']='event';event['data']['object']['object']='checkout.session'
    body=json.dumps(event);timestamp=str(int(time.time()))
    digest=hmac.new(b'whsec_test',f'{timestamp}.{body}'.encode(),hashlib.sha256).hexdigest()
    r=APIClient().post('/api/payments/webhook/',data=body,content_type='application/json',
        HTTP_STRIPE_SIGNATURE=f't={timestamp},v1={digest}')
    assert r.status_code==200
    b.refresh_from_db();assert b.status=='confirmed'
