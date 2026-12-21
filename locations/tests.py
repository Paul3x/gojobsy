from types import SimpleNamespace

import pytest
from django.test import RequestFactory
from django.urls import reverse

from conftest import make_address
from locations.models import Address
from locations.utils import distance_between, distance_unit, get_client_ip, get_location_from_ip, valid_country

pytestmark = pytest.mark.django_db

ADDRESS = {'name': 'Home', 'street_address': '1 Main St', 'city': 'Kennesaw', 'state': 'GA',
           'postal_code': '30144', 'country': 'US'}


@pytest.fixture
def opencage(monkeypatch, settings):
    """Fake OpenCage: every lookup finds (34.0, -84.6). Returns the list of looked-up addresses."""
    settings.OPENCAGE_API_KEY = 'test-key'
    calls = []

    def fake_get(url, params, timeout):
        calls.append(params['q'])
        return SimpleNamespace(status_code=200, json=lambda: {'results': [{'geometry': {'lat': 34.0, 'lng': -84.6}}]})
    monkeypatch.setattr('locations.models.requests.get', fake_get)
    return calls


def test_check_address_shows_map_without_saving(alice_client, user, opencage):
    response = alice_client.post(reverse('locations:add_address'), ADDRESS)

    assert response.status_code == 200
    assert response.context['is_checked']
    assert 'openstreetmap.org' in response.context['map_url']
    assert not Address.objects.exists()


def test_save_address_adds_it_and_sets_primary(alice_client, user, opencage):
    response = alice_client.post(reverse('locations:add_address'), {**ADDRESS, 'saveAddress': '1'})

    assert response.url == reverse('accounts:edit_profile') + '#address'
    address = user.address_book.get()
    assert address.get_lat_lon() == (34.0, -84.6)
    user.refresh_from_db()
    assert user.address == address


def test_check_then_save_looks_up_only_once(alice_client, opencage):
    alice_client.post(reverse('locations:add_address'), ADDRESS)
    alice_client.post(reverse('locations:add_address'), {**ADDRESS, 'saveAddress': '1'})

    assert len(opencage) == 1


def test_saving_the_same_address_again_reuses_it(alice_client, user, opencage):
    alice_client.post(reverse('locations:add_address'), {**ADDRESS, 'saveAddress': '1'})
    alice_client.post(reverse('locations:add_address'), {**ADDRESS, 'name': 'Renamed', 'saveAddress': '1'})

    assert user.address_book.get().name == 'Renamed'


def test_second_address_does_not_replace_primary(alice_client, user, opencage):
    first = make_address(user)

    alice_client.post(reverse('locations:add_address'), {**ADDRESS, 'street_address': '9 Elm St', 'saveAddress': '1'})

    user.refresh_from_db()
    assert user.address == first
    assert user.address_book.count() == 2


def test_address_still_saves_when_lookup_is_unavailable(alice_client, user):
    response = alice_client.post(reverse('locations:add_address'), {**ADDRESS, 'saveAddress': '1'})

    assert response.status_code == 302
    assert not user.address_book.get().is_address_located()


def test_client_cannot_set_coordinates(alice_client, user, opencage):
    alice_client.post(reverse('locations:add_address'), {**ADDRESS, 'latitude': '1', 'longitude': '1', 'saveAddress': '1'})

    assert user.address_book.get().get_lat_lon() == (34.0, -84.6)


def test_add_address_requires_login(client, db):
    assert client.get(reverse('locations:add_address')).url.startswith(reverse('accounts:login'))


def test_locate_handles_rejected_key(monkeypatch, settings):
    settings.OPENCAGE_API_KEY = 'bad-key'
    monkeypatch.setattr('locations.models.requests.get', lambda *a, **k: SimpleNamespace(
        status_code=401, json=lambda: {'status': {'message': 'invalid key'}}))

    assert Address(**ADDRESS).locate() == (None, None)


def test_map_url_empty_without_coordinates():
    assert Address(**ADDRESS).get_map_url() == ''


def test_address_str_skips_blank_parts():
    assert str(Address(**{**ADDRESS, 'state': ''})) == '1 Main St, Kennesaw, 30144, United States of America'


@pytest.mark.parametrize('code, expected', [('us', 'US'), (' gb ', 'GB'), ('XX', None), ('', None), (None, None)])
def test_valid_country(code, expected):
    assert valid_country(code) == expected


@pytest.mark.parametrize('code, unit', [('US', 'miles'), ('GB', 'miles'), ('CA', 'km'), ('FR', 'km'), (None, 'miles')])
def test_distance_unit(code, unit):
    assert distance_unit(code) == unit


def test_distance_between():
    atlanta, kennesaw = (33.749, -84.388), (34.0234, -84.6155)
    assert 22 < distance_between(atlanta, kennesaw, 'miles') < 24
    assert 36 < distance_between(atlanta, kennesaw, 'km') < 38


def test_get_client_ip_prefers_forwarded_for():
    request = RequestFactory().get('/', HTTP_X_FORWARDED_FOR='203.0.113.5, 10.0.0.1', REMOTE_ADDR='10.0.0.1')
    assert get_client_ip(request) == '203.0.113.5'


def test_location_from_private_ip_is_unknown_in_production():
    assert get_location_from_ip('127.0.0.1') == (None, None, None, None)


def test_location_from_ip_handles_network_failure():
    assert get_location_from_ip('203.0.113.5') == (None, None, None, None)
