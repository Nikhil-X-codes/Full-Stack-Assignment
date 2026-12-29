import pytest
from django.core.cache import cache
from rest_framework.test import APIClient
from market.models import User,Session
from django.utils import timezone
from datetime import timedelta

@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()

@pytest.fixture
def creator(db):
    return User.objects.create_user(username='creator',role='creator',display_name='Guide')

@pytest.fixture
def member(db):
    return User.objects.create_user(username='member',display_name='Member')

@pytest.fixture
def other(db):
    return User.objects.create_user(username='other',role='creator')

@pytest.fixture
def session(creator):
    return Session.objects.create(creator=creator,title='Calm',description='Rest and reflect.',category='meditation',
        starts_at=timezone.now()+timedelta(days=2),capacity=2)

@pytest.fixture
def member_client(member):
    client=APIClient();client.force_authenticate(member);return client

@pytest.fixture
def creator_client(creator):
    client=APIClient();client.force_authenticate(creator);return client
