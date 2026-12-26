from io import StringIO

import pytest
from django.core.management import call_command
from django.urls import reverse

from conftest import make_address, make_user
from services.data import job_types_data
from services.forms import JobRequestForm
from services.models import FlaggedRequest, JobCategory, JobRequest, JobType, ProviderInfo
from services.views import _has_date_in_range

pytestmark = pytest.mark.django_db


def job_request_data(address, **overrides):
    data = {'description': 'Wash my dog', 'address': address.id, 'recurring': '', 'job_dates': '2027-01-10, 2027-01-03',
            'transportation_preference': 'meet_at_address', 'can_pick_up_distance': '3'}
    data.update(overrides)
    return data


# --- Create / edit / delete job requests ---

def test_create_job_request(alice_client, user, job_type):
    address = make_address(user)

    response = alice_client.post(reverse('services:create_job_request', kwargs={'job_type_id': job_type.id}),
                                 job_request_data(address, transportation_preference='can_pick_up'))

    assert response.url == reverse('services:list_my_requests')
    job_request = JobRequest.objects.get()
    assert job_request.owner == user
    assert job_request.job_type == job_type
    assert job_request.job_dates == ['2027-01-03', '2027-01-10']  # sorted
    assert job_request.can_pick_up
    assert job_request.can_pick_up_distance == 3


def test_create_job_request_without_dates(alice_client, user, job_type):
    address = make_address(user)

    alice_client.post(reverse('services:create_job_request', kwargs={'job_type_id': job_type.id}),
                      job_request_data(address, job_dates='', recurring='W'))

    job_request = JobRequest.objects.get()
    assert job_request.job_dates is None
    assert job_request.recurring == 'W'
    assert not job_request.can_pick_up


def test_cannot_create_job_request_at_someone_elses_address(alice_client, user, other_user, job_type):
    make_address(user)
    theirs = make_address(other_user)

    response = alice_client.post(reverse('services:create_job_request', kwargs={'job_type_id': job_type.id}),
                                 job_request_data(theirs))

    assert response.status_code == 200
    assert 'address' in response.context['form'].errors
    assert not JobRequest.objects.exists()


def test_cannot_create_job_request_for_hidden_job_type(alice_client, user, job_type):
    job_type.is_visible = False
    job_type.save()

    response = alice_client.get(reverse('services:create_job_request', kwargs={'job_type_id': job_type.id}))

    assert response.status_code == 404


def test_edit_job_request(alice_client, job_request):
    response = alice_client.post(reverse('services:edit_job_request', kwargs={'job_request_id': job_request.id}),
                                 job_request_data(job_request.address, description='Wash my cat'))

    assert response.status_code == 302
    job_request.refresh_from_db()
    assert job_request.description == 'Wash my cat'


def test_only_the_owner_can_edit_a_job_request(client, other_user, job_request):
    client.force_login(other_user)
    url = reverse('services:edit_job_request', kwargs={'job_request_id': job_request.id})

    assert client.get(url).status_code == 404
    client.post(url, job_request_data(job_request.address, description='Hacked'))
    job_request.refresh_from_db()
    assert job_request.description == 'Wash my dog'


def test_delete_job_request(alice_client, job_request):
    response = alice_client.post(reverse('services:delete_job_request', kwargs={'job_request_id': job_request.id}))

    assert response.status_code == 302
    assert not JobRequest.objects.exists()


def test_only_the_owner_can_delete_a_job_request(client, other_user, job_request):
    client.force_login(other_user)

    response = client.post(reverse('services:delete_job_request', kwargs={'job_request_id': job_request.id}))

    assert response.status_code == 404
    assert JobRequest.objects.exists()


def test_delete_job_request_requires_post(alice_client, job_request):
    response = alice_client.get(reverse('services:delete_job_request', kwargs={'job_request_id': job_request.id}))

    assert response.status_code == 405
    assert JobRequest.objects.exists()


@pytest.mark.parametrize('name', ['list_my_requests', 'list_job_requests'])
def test_request_pages_require_login(client, db, name):
    response = client.get(reverse(f'services:{name}'))

    assert response.url.startswith(reverse('accounts:login'))


# --- Viewing a job request ---

def test_owner_sees_interested_users(alice_client, other_user, job_request):
    make_address(other_user, latitude=34.01)
    FlaggedRequest.objects.create(interested_user=other_user, job_request=job_request, is_interested=True)

    response = alice_client.get(reverse('services:view_job_request', kwargs={'job_request_id': job_request.id}))

    assert response.context['owner_view']
    [[interested, distance]] = response.context['interested_users']
    assert interested == other_user
    assert 0 < distance < 1  # miles
    assert response.context['dates'] == ['Sun, Jan 10 2027']


def test_other_user_sees_distance_and_interest(client, other_user, job_request):
    make_address(other_user, latitude=34.01)
    client.force_login(other_user)

    response = client.get(reverse('services:view_job_request', kwargs={'job_request_id': job_request.id}))

    assert not response.context['owner_view']
    assert not response.context['is_user_interested']
    assert response.context['job_distance'] is not None


@pytest.mark.parametrize('as_owner, fallback', [(True, 'list_my_requests'), (False, 'list_job_requests')])
def test_back_button_falls_back_to_list(client, user, other_user, job_request, as_owner, fallback):
    client.force_login(user if as_owner else other_user)

    response = client.get(reverse('services:view_job_request', kwargs={'job_request_id': job_request.id}))

    assert f'window.location.href = "{reverse(f"services:{fallback}")}"' in response.content.decode()


# --- Finding job requests ---

def search(client, job_type, **params):
    params.setdefault('category', job_type.category_id)
    params.setdefault('job_type', job_type.id)
    return client.get(reverse('services:list_job_requests'), params)


def test_search_finds_nearby_job_requests(client, other_user, job_request):
    make_address(other_user, latitude=34.05)  # ~3.5 miles away
    client.force_login(other_user)

    response = search(client, job_request.job_type, distance=5)

    assert [item for item, _ in response.context['job_requests']] == [job_request]


def test_search_leaves_out_distant_job_requests(client, other_user, job_request):
    make_address(other_user, latitude=35.0)  # ~69 miles away
    client.force_login(other_user)

    response = search(client, job_request.job_type, distance=30)

    assert response.context['job_requests'] == []


def test_search_filters_by_date(client, other_user, job_request):
    make_address(other_user)
    client.force_login(other_user)

    in_range = search(client, job_request.job_type, start_date='2027-01-01', end_date='2027-01-31')
    out_of_range = search(client, job_request.job_type, start_date='2027-02-01')

    assert len(in_range.context['job_requests']) == 1
    assert out_of_range.context['job_requests'] == []


def test_search_ignores_bad_parameters(client, other_user, job_request):
    make_address(other_user)
    client.force_login(other_user)

    response = search(client, job_request.job_type, distance='999', start_date='not-a-date', country='XX')

    assert response.status_code == 200
    assert response.context['distance'] == 30
    assert response.context['start_date'] is None
    assert response.context['country'] == 'US'


def test_search_by_postal_code_uses_lookup(client, other_user, job_request, monkeypatch):
    client.force_login(other_user)
    looked_up = []

    def fake_lookup(zip_code, country):
        looked_up.append((zip_code, country))
        return (34.0, -84.6)
    monkeypatch.setattr('services.views.get_zip_to_lat_lon', fake_lookup)

    response = search(client, job_request.job_type, zip_code='30144', country='US')

    assert looked_up == [('30144', 'US')]
    assert len(response.context['job_requests']) == 1


def test_search_without_any_location_shows_an_error(client, other_user, job_request):
    client.force_login(other_user)  # no address, and the IP guess finds nothing in tests

    response = search(client, job_request.job_type)

    assert response.context['job_requests'] == []
    assert any('estimate your location' in str(m) for m in response.context['messages'])


@pytest.mark.parametrize('dates, start, end, expected', [
    (None, '2027-01-01', None, True),          # undated jobs always match
    (['2027-01-10'], None, None, True),
    (['2027-01-10'], '2027-01-10', '2027-01-10', True),
    (['2027-01-10'], '2027-01-11', None, False),
    (['2027-01-10'], None, '2027-01-09', False),
    (['2026-12-01', '2027-03-01'], '2027-02-01', None, True),
])
def test_has_date_in_range(dates, start, end, expected):
    assert _has_date_in_range(dates, start, end) is expected


# --- Flagging interest ---

def flag(client, job_request, action):
    return client.post(reverse('services:list_job_requests'), {'job_request_id': job_request.id, 'action': action})


def test_flag_and_unflag_interest(client, other_user, job_request):
    client.force_login(other_user)

    assert flag(client, job_request, 'flag').status_code == 302
    assert FlaggedRequest.objects.get().is_interested

    flag(client, job_request, 'unflag')
    assert not FlaggedRequest.objects.get().is_interested


def test_flagging_twice_keeps_one_row(client, other_user, job_request):
    client.force_login(other_user)

    flag(client, job_request, 'flag')
    flag(client, job_request, 'flag')

    assert FlaggedRequest.objects.count() == 1


def test_flag_unknown_job_request(client, other_user, db):
    client.force_login(other_user)

    response = client.post(reverse('services:list_job_requests'), {'job_request_id': '999', 'action': 'flag'})

    assert response.status_code == 404


def test_toggle_interest(client, other_user, job_request):
    client.force_login(other_user)
    url = reverse('services:toggle_interest', kwargs={'job_request_id': job_request.id})

    assert client.post(url).json() == {'is_interested': True}
    assert client.post(url).json() == {'is_interested': False}


def test_my_requests_lists_interested_users(alice_client, other_user, job_request):
    FlaggedRequest.objects.create(interested_user=other_user, job_request=job_request, is_interested=True)

    response = alice_client.get(reverse('services:list_my_requests'))

    assert response.context['processed_requests'] == {job_request: [[other_user, None]]}


def test_my_requests_with_job_type_goes_to_create_form(alice_client, user, job_type):
    make_address(user)

    response = alice_client.get(reverse('services:list_my_requests'), {'job_type': job_type.id})

    assert response.url == reverse('services:create_job_request', kwargs={'job_type_id': job_type.id})


def test_my_requests_with_job_type_needs_an_address_first(alice_client, job_type):
    response = alice_client.get(reverse('services:list_my_requests'), {'job_type': job_type.id})

    assert response.status_code == 200


# --- Finding providers ---

def test_list_providers_for_job_type(client, user, job_type):
    provider = make_user('pat')
    make_address(provider, latitude=34.01)
    ProviderInfo.objects.create(owner=provider).job_types.add(job_type)
    make_address(user)
    client.force_login(user)

    response = client.get(reverse('services:list_service_providers_preselected', kwargs={'job_type_id': job_type.id}))

    assert [p for p, _ in response.context['providers']] == [provider]
    assert response.context['category_id'] == job_type.category_id


def test_list_providers_anonymous_without_location(client, job_type):
    response = client.get(reverse('services:list_service_providers'))

    assert response.status_code == 200
    assert response.context['providers'] == []


def test_list_providers_unknown_job_type(client, db):
    response = client.get(reverse('services:list_service_providers_preselected', kwargs={'job_type_id': 999}))

    assert response.status_code == 404


def test_get_job_types_returns_visible_types_with_other_last(client, job_type):
    category = job_type.category
    JobType.objects.create(name='Other', category=category)
    JobType.objects.create(name='Dog Walking', category=category)
    JobType.objects.create(name='Hidden', category=category, is_visible=False)

    response = client.get(reverse('services:get_job_types'), {'category_id': category.id})

    assert [item['name'] for item in response.json()] == ['Dog Walking', 'Pet Grooming', 'Other']


def test_get_job_types_bad_category(client, db):
    assert client.get(reverse('services:get_job_types'), {'category_id': 'abc'}).json() == []


# --- Job request form ---

def test_job_request_form_edit_round_trips_multiple_dates(user, job_type):
    """The edit form must show saved dates the way it reads them back (comma separated)."""
    address = make_address(user)
    job_request = JobRequest.objects.create(owner=user, job_type=job_type, description='x', address=address,
                                            job_dates=['2027-01-03', '2027-01-10'])
    shown = JobRequestForm(instance=job_request, user=user).fields['job_dates'].initial

    form = JobRequestForm(job_request_data(address, job_dates=shown), instance=job_request, user=user)

    assert form.is_valid(), form.errors
    assert form.cleaned_data['job_dates'] == ['2027-01-03', '2027-01-10']


def test_job_request_form_rejects_invalid_dates(user):
    address = make_address(user)

    form = JobRequestForm(job_request_data(address, job_dates='2027-13-45, tomorrow'), user=user)

    assert not form.is_valid()
    assert '2027-13-45' in form.errors['job_dates'][0]


def test_invalid_date_is_not_saved(alice_client, user, job_type):
    address = make_address(user)

    response = alice_client.post(reverse('services:create_job_request', kwargs={'job_type_id': job_type.id}),
                                 job_request_data(address, job_dates='tomorrow'))

    assert response.status_code == 200
    assert not JobRequest.objects.exists()


def test_job_dates_accept_line_breaks_and_drop_duplicates(user):
    form = JobRequestForm(job_request_data(make_address(user), job_dates='2027-01-10\n2027-01-03, 2027-01-10'), user=user)

    assert form.is_valid(), form.errors
    assert form.cleaned_data['job_dates'] == ['2027-01-03', '2027-01-10']


# --- populate_job_types command ---

def test_populate_job_types_loads_data_and_hides_removed_entries(db):
    old_category = JobCategory.objects.create(name='Retired Category')
    first_category = next(iter(job_types_data))
    old_type = JobType.objects.create(name='Retired Type', category=JobCategory.objects.create(name=first_category))

    call_command('populate_job_types', stdout=StringIO())

    expected_types = sum(len(details['job_types']) for details in job_types_data.values())
    assert JobType.objects.filter(is_visible=True).count() == expected_types
    old_category.refresh_from_db()
    old_type.refresh_from_db()
    assert not old_category.is_visible
    assert not old_type.is_visible
