import socket

import pytest
from django.core.cache import cache

from accounts.models import AppUser
from locations.models import Address
from services.models import JobCategory, JobRequest, JobType

PASSWORD = 'Str0ng-test-pass!'


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail any real network connection (OpenAI, OpenCage, Nominatim, ipinfo.io, SMTP)."""
    def refuse(*args, **kwargs):
        raise ConnectionRefusedError('Network access is disabled in tests')
    monkeypatch.setattr(socket.socket, 'connect', refuse)


@pytest.fixture(autouse=True)
def clear_cache():
    """Rate-limit counters and lookups live in the cache; start each test empty."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def ai_log(monkeypatch):
    """Record AI feedback entries instead of writing the real log file."""
    entries = []
    monkeypatch.setattr('gojobsy.views.save_user_input',
                        lambda *args, **kwargs: entries.append((args, kwargs)) or True)
    return entries


def make_user(username, **extra):
    extra.setdefault('email', f'{username}@example.com')
    return AppUser.objects.create_user(username=username, password=PASSWORD, **extra)


def make_address(user=None, **extra):
    fields = {'name': 'Home', 'street_address': '1 Main St', 'city': 'Kennesaw', 'state': 'GA',
              'postal_code': '30144', 'country': 'US', 'latitude': 34.0, 'longitude': -84.6}
    fields.update(extra)
    address = Address.objects.create(**fields)
    if user is not None:
        user.address_book.add(address)
        if user.address is None:
            user.address = address
            user.save()
    return address


@pytest.fixture
def user(db):
    return make_user('alice', first_name='Alice', last_name='Able')


@pytest.fixture
def other_user(db):
    return make_user('bob', first_name='Bob', last_name='Baker')


@pytest.fixture
def alice_client(client, user):
    client.force_login(user)
    return client


@pytest.fixture
def job_type(db):
    category = JobCategory.objects.create(name='Pet Services')
    return JobType.objects.create(name='Pet Grooming', category=category)


@pytest.fixture
def job_request(user, job_type):
    return JobRequest.objects.create(owner=user, job_type=job_type, description='Wash my dog',
                                     address=make_address(user), job_dates=['2027-01-10'])
