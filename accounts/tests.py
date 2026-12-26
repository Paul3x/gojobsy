import json
import time
from unittest.mock import patch
from io import BytesIO

import pytest
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from PIL import Image
import boto3
from django.core.files.storage import default_storage
from django.core.management import call_command
from moto import mock_aws
from moto.core import DEFAULT_ACCOUNT_ID
from moto.ses.models import ses_backends
from io import StringIO

from accounts.forms import BOT_MESSAGE, LOGIN_FAILURES_PER_USER, SIGNUPS_PER_IP, signup_form_token
from accounts.models import AppUser, ModerationStatus, Rating, RatingHelpful
from accounts.utils import rating_to_stars
from conftest import PASSWORD, make_address, make_user
from services.models import ProviderInfo

pytestmark = pytest.mark.django_db


# --- Registration and email verification ---

def shown_token(seconds_ago=60):
    """A form token as if the sign-up form had been shown this many seconds ago."""
    with patch('accounts.forms.time.time', return_value=time.time() - seconds_ago):
        return signup_form_token()


def register(client, username='carol', **overrides):
    data = {'username': username, 'first_name': 'Carol', 'last_name': 'Cook', 'email': f'{username}@example.com',
            'password1': PASSWORD, 'password2': PASSWORD, 'website': '', 'form_token': shown_token()}
    data.update(overrides)
    return client.post(reverse('accounts:register'), data)


def test_register_page_includes_a_form_token_and_hidden_trap_field(client):
    html = client.get(reverse('accounts:register')).content.decode()

    assert 'name="form_token"' in html
    assert 'name="website"' in html
    assert 'aria-hidden="true"' in html


@pytest.mark.parametrize('overrides', [
    {'website': 'http://spam.example'},          # honeypot filled in
    {'form_token': ''},                          # token missing
    {'form_token': 'tampered:token'},            # token forged
    {'seconds_ago': 1},                          # submitted too fast
    {'seconds_ago': 2 * 24 * 60 * 60},           # form older than a day
])
def test_register_rejects_bots(client, overrides):
    if 'seconds_ago' in overrides:
        overrides = {'form_token': shown_token(overrides['seconds_ago'])}
    response = register(client, **overrides)

    assert response.status_code == 200
    assert BOT_MESSAGE in response.content.decode()
    assert not AppUser.objects.filter(username='carol').exists()


def test_register_limits_accounts_per_ip(client):
    for i in range(SIGNUPS_PER_IP):
        assert register(client, username=f'user{i}').status_code == 302
        client.logout()

    response = register(client, username='one-too-many')

    assert response.status_code == 200
    assert 'Too many accounts' in response.content.decode()
    assert not AppUser.objects.filter(username='one-too-many').exists()


def test_register_creates_user_logs_in_and_sends_verification_email(client):
    response = register(client)

    user = AppUser.objects.get(username='carol')
    assert response.status_code == 302
    assert response.url == reverse('accounts:profile', kwargs={'profile_name': 'carol'})
    assert not user.email_verified
    assert client.session['_auth_user_id'] == str(user.pk)
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ['carol@example.com']
    assert '/accounts/verify/' in mail.outbox[0].body


def test_register_rejects_mismatched_passwords(client):
    response = register(client, password2='something-else-1!')

    assert response.status_code == 200
    assert not AppUser.objects.filter(username='carol').exists()
    assert mail.outbox == []


def test_register_requires_email(client):
    register(client, email='')

    assert not AppUser.objects.filter(username='carol').exists()


def test_register_still_succeeds_when_email_cannot_be_sent(client, settings):
    settings.EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'  # the network is blocked in tests

    response = register(client)

    assert response.status_code == 302
    assert AppUser.objects.filter(username='carol').exists()


def test_register_sends_verification_email_through_ses(client, settings, monkeypatch):
    for key, value in {'AWS_ACCESS_KEY_ID': 'test', 'AWS_SECRET_ACCESS_KEY': 'test',
                       'AWS_DEFAULT_REGION': 'us-east-1'}.items():
        monkeypatch.setenv(key, value)
    settings.EMAIL_BACKEND = 'django_ses.SESBackend'
    with mock_aws():
        ses = boto3.client('ses', region_name='us-east-1')
        ses.verify_domain_identity(Domain='gojobsy.com')

        response = register(client)

        assert response.status_code == 302
        sent = ses_backends[DEFAULT_ACCOUNT_ID]['us-east-1'].sent_messages
        assert len(sent) == 1
        assert 'From: no_reply@gojobsy.com' in sent[0].raw_data
    assert not [m for m in response.wsgi_request._messages if 'verification email' in str(m)]


def verify_url(user, token=None):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return reverse('accounts:verify_email', kwargs={'uidb64': uid, 'token': token or default_token_generator.make_token(user)})


def test_verify_email_with_valid_token(client, user):
    response = client.get(verify_url(user))

    user.refresh_from_db()
    assert user.email_verified
    assert response.url == reverse('accounts:login')


def test_verify_email_with_bad_token(client, user):
    client.get(verify_url(user, token='bad-token'))

    user.refresh_from_db()
    assert not user.email_verified


def test_verify_email_with_garbage_uid(client):
    response = client.get(reverse('accounts:verify_email', kwargs={'uidb64': '!!!', 'token': 'x'}))

    assert response.status_code == 302


def test_resend_verification_is_rate_limited(alice_client, user):
    url = reverse('accounts:send_verification_email')

    alice_client.get(url)
    alice_client.get(url)

    assert len(mail.outbox) == 1
    user.refresh_from_db()
    assert user.last_verification_email_sent is not None


def test_resend_verification_allowed_after_wait(alice_client, user):
    user.last_verification_email_sent = timezone.now() - timezone.timedelta(minutes=4)
    user.save()

    alice_client.get(reverse('accounts:send_verification_email'))

    assert len(mail.outbox) == 1


# --- Log in ---

def login(client, username='alice', password=PASSWORD):
    return client.post(reverse('accounts:login'), {'username': username, 'password': password})


def test_login_and_logout(client, user):
    response = login(client)
    assert response.status_code == 302
    assert client.session['_auth_user_id'] == str(user.pk)

    client.post(reverse('accounts:logout'))
    assert '_auth_user_id' not in client.session


def test_login_returns_to_the_page_that_asked_for_it(client, user):
    target = reverse('services:list_my_requests')
    page = client.get(reverse('accounts:login'), {'next': target})
    assert f'name="next" value="{target}"' in page.content.decode()

    response = client.post(reverse('accounts:login'), {'username': 'alice', 'password': PASSWORD, 'next': target})

    assert response.url == target


def test_login_wrong_password(client, user):
    response = login(client, password='wrong')

    assert response.status_code == 200
    assert '_auth_user_id' not in client.session


def test_login_locks_out_after_repeated_failures(client, user):
    for _ in range(LOGIN_FAILURES_PER_USER):
        login(client, password='wrong')

    response = login(client)  # correct password, but locked out

    assert '_auth_user_id' not in client.session
    assert 'Too many failed log-in attempts' in response.content.decode()


def test_login_lockout_is_per_username(client, user, other_user):
    for _ in range(LOGIN_FAILURES_PER_USER):
        login(client, password='wrong')

    login(client, username='bob')

    assert client.session['_auth_user_id'] == str(other_user.pk)


# --- Profile pages ---

def test_profile_page_is_public(client, user):
    response = client.get(reverse('accounts:profile', kwargs={'profile_name': 'alice'}))

    assert response.status_code == 200
    assert response.context['view_user'] == user


def test_profile_page_unknown_user(client, db):
    response = client.get(reverse('accounts:profile', kwargs={'profile_name': 'nobody'}))

    assert response.status_code == 404


@pytest.mark.parametrize('name', ['edit_profile', 'address_book', 'new_profile', 'send_verification_email'])
def test_account_pages_require_login(client, db, name):
    response = client.get(reverse(f'accounts:{name}'))

    assert response.status_code == 302
    assert response.url.startswith(reverse('accounts:login'))


def profile_data(user, **overrides):
    data = {'first_name': user.first_name, 'last_name': user.last_name, 'phone_number': '', 'intro': '',
            'email': user.email, 'vehicle_type': ''}
    data.update(overrides)
    return data


def test_edit_profile_saves_changes(alice_client, user, job_type):
    response = alice_client.post(reverse('accounts:edit_profile'),
                                 profile_data(user, intro='Hello', is_pro='on', job_types=[job_type.id]))

    assert response.status_code == 302
    user.refresh_from_db()
    assert user.intro == 'Hello'
    assert user.is_pro
    assert list(ProviderInfo.objects.get(owner=user).job_types.all()) == [job_type]


def test_edit_profile_changing_email_clears_verification(alice_client, user):
    user.email_verified = True
    user.save()

    alice_client.post(reverse('accounts:edit_profile'), profile_data(user, email='new@example.com'))

    user.refresh_from_db()
    assert user.email == 'new@example.com'
    assert not user.email_verified


def test_edit_profile_invalid_saves_nothing(alice_client, user, job_type):
    response = alice_client.post(reverse('accounts:edit_profile'),
                                 profile_data(user, intro='Changed', phone_number='not-a-phone', job_types=[job_type.id]))

    assert response.status_code == 200
    assert response.context['active_tab'] == 'about'
    user.refresh_from_db()
    assert user.intro == ''
    assert not ProviderInfo.objects.get(owner=user).job_types.exists()


def image_upload(name='me.png', size=(20, 20)):
    buffer = BytesIO()
    Image.new('RGB', size, 'blue').save(buffer, format='PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


def test_edit_profile_uploads_image(alice_client, user):
    response = alice_client.post(reverse('accounts:edit_profile'), profile_data(user, profile_image=image_upload()))

    assert response.status_code == 302
    user.refresh_from_db()
    assert user.profile_image.name.startswith('users/')
    assert user.profile_image.width == 20


def test_edit_profile_rejects_non_image_upload(alice_client, user):
    fake = SimpleUploadedFile('me.png', b'not really an image', content_type='image/png')

    response = alice_client.post(reverse('accounts:edit_profile'), profile_data(user, profile_image=fake))

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.profile_image.name == 'defaultm_150.jpg'


# --- Address book ---

def test_set_primary_address(alice_client, user):
    make_address(user)
    second = make_address(user, name='Work', street_address='2 Main St')

    response = alice_client.post(reverse('accounts:set_primary_address', kwargs={'address_id': second.id}))

    assert response.json()['success']
    user.refresh_from_db()
    assert user.address == second


def test_cannot_set_someone_elses_address(alice_client, user, other_user):
    theirs = make_address(other_user)

    response = alice_client.post(reverse('accounts:set_primary_address', kwargs={'address_id': theirs.id}))

    assert response.status_code == 404


def test_set_primary_address_requires_post(alice_client, user):
    address = make_address(user)

    response = alice_client.get(reverse('accounts:set_primary_address', kwargs={'address_id': address.id}))

    assert response.status_code == 405


def test_delete_address(alice_client, user):
    address = make_address(user)

    response = alice_client.post(reverse('accounts:delete_address', kwargs={'address_id': address.id}))

    assert response.json()['success']
    assert not user.address_book.exists()
    user.refresh_from_db()
    assert user.address is None


def test_cannot_delete_address_used_by_a_job_request(alice_client, job_request):
    address = job_request.address

    response = alice_client.post(reverse('accounts:delete_address', kwargs={'address_id': address.id}))

    assert not response.json()['success']
    assert response.json()['message']
    address.refresh_from_db()


def test_cannot_delete_someone_elses_address(alice_client, other_user):
    theirs = make_address(other_user)

    response = alice_client.post(reverse('accounts:delete_address', kwargs={'address_id': theirs.id}))

    assert response.status_code == 404
    assert other_user.address_book.filter(id=theirs.id).exists()


# --- Reviews ---

def review_url(username):
    return reverse('accounts:edit_review', kwargs={'profile_name': username})


def test_leave_a_review(alice_client, user, other_user):
    response = alice_client.post(review_url('bob'), {'score': '4', 'comment': 'Great'})

    assert response.status_code == 302
    rating = Rating.objects.get(user=user, rated_user=other_user)
    assert rating.score == 4
    assert other_user.average_rating() == 4


def test_editing_a_review_updates_it(alice_client, user, other_user):
    alice_client.post(review_url('bob'), {'score': '4', 'comment': 'Great'})
    alice_client.post(review_url('bob'), {'score': '2', 'comment': 'Changed my mind'})

    assert Rating.objects.filter(user=user, rated_user=other_user).count() == 1
    assert Rating.objects.get(user=user).score == 2


def test_cannot_review_yourself(alice_client, user):
    alice_client.post(review_url('alice'), {'score': '5'})

    assert not Rating.objects.exists()


@pytest.mark.parametrize('score', ['0', '6', 'abc', ''])
def test_review_score_must_be_1_to_5(alice_client, other_user, score):
    response = alice_client.post(review_url('bob'), {'score': score})

    assert response.status_code == 200
    assert not Rating.objects.exists()


def test_average_rating_only_counts_published(other_user):
    for name, score, status in [('r1', 5, ModerationStatus.PUBLISHED), ('r2', 3, ModerationStatus.PUBLISHED),
                                ('r3', 1, ModerationStatus.SUPPRESSED)]:
        Rating.objects.create(user=make_user(name), rated_user=other_user, score=score, status=status)

    assert other_user.average_rating() == 4


def test_average_rating_with_no_reviews(user):
    assert user.average_rating() == 0


@pytest.mark.parametrize('average, stars', [
    (0, [0, 0, 0, 0, 0]),
    (2.5, [2, 2, 1, 0, 0]),
    (4.9, [2, 2, 2, 2, 1]),
    (5, [2, 2, 2, 2, 2]),
])
def test_rating_to_stars(average, stars):
    assert rating_to_stars(average) == stars


# --- Helpful votes ---

@pytest.fixture
def rating(user, other_user):
    return Rating.objects.create(user=other_user, rated_user=make_user('dave'), score=5)


def vote(client, rating, payload):
    return client.post(reverse('accounts:vote_helpful', kwargs={'review_id': rating.id}),
                       data=json.dumps(payload), content_type='application/json')


def test_vote_helpful_counts_one_vote_per_user(alice_client, rating):
    assert vote(alice_client, rating, {'is_helpful': True}).json()['helpful_count'] == 1
    assert vote(alice_client, rating, {'is_helpful': False}).json() == {
        'success': True, 'helpful_count': 0, 'unhelpful_count': 1}
    assert RatingHelpful.objects.filter(rating=rating).count() == 1


def test_voting_the_same_way_twice_removes_the_vote(alice_client, rating):
    vote(alice_client, rating, {'is_helpful': 'true'})
    data = vote(alice_client, rating, {'is_helpful': 'true'}).json()

    assert data['helpful_count'] == 0
    assert data['unhelpful_count'] == 0


@pytest.mark.parametrize('body', ['not json', '[]', '{}'])
def test_vote_helpful_rejects_bad_input(alice_client, rating, body):
    response = alice_client.post(reverse('accounts:vote_helpful', kwargs={'review_id': rating.id}),
                                 data=body, content_type='application/json')

    assert response.status_code == 400


def test_vote_helpful_requires_login(client, rating):
    response = vote(client, rating, {'is_helpful': True})

    assert response.status_code == 302
    assert not RatingHelpful.objects.exists()


# --- Media storage: S3 (simulated with moto) and the sync_media command ---

BUCKET = 'gojobsy-test-media'


@pytest.fixture
def s3(settings, monkeypatch):
    """Point uploads at a simulated S3 bucket, as production does."""
    for key, value in {'AWS_ACCESS_KEY_ID': 'test', 'AWS_SECRET_ACCESS_KEY': 'test',
                       'AWS_DEFAULT_REGION': 'us-east-1'}.items():
        monkeypatch.setenv(key, value)
    with mock_aws():
        client = boto3.client('s3', region_name='us-east-1')
        client.create_bucket(Bucket=BUCKET)
        settings.STORAGES = {**settings.STORAGES, 'default': {
            'BACKEND': 'storages.backends.s3.S3Storage',
            'OPTIONS': {'bucket_name': BUCKET, 'region_name': 'us-east-1', 'querystring_auth': False,
                        'file_overwrite': False, 'default_acl': None}}}
        yield client


def bucket_keys(client):
    return sorted(item['Key'] for item in client.list_objects_v2(Bucket=BUCKET).get('Contents', []))


def test_profile_image_upload_goes_to_s3(alice_client, user, s3):
    alice_client.post(reverse('accounts:edit_profile'), profile_data(user, profile_image=image_upload()))

    user.refresh_from_db()
    assert bucket_keys(s3) == [user.profile_image.name]
    assert user.profile_image.url == f'https://{BUCKET}.s3.amazonaws.com/{user.profile_image.name}'


def test_sync_media_uploads_defaults_and_folder_to_s3(s3, tmp_path):
    (tmp_path / 'users').mkdir()
    (tmp_path / 'users' / 'old.png').write_bytes(b'png')

    call_command('sync_media', str(tmp_path), stdout=StringIO())
    call_command('sync_media', str(tmp_path), stdout=StringIO())  # second run changes nothing

    assert bucket_keys(s3) == ['defaultf_150.jpg', 'defaultm_150.jpg', 'users/old.png']


def test_sync_media_to_local_folder_keeps_existing_files(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    (tmp_path / 'defaultm_150.jpg').write_bytes(b'custom')

    call_command('sync_media', stdout=StringIO())

    assert (tmp_path / 'defaultm_150.jpg').read_bytes() == b'custom'
    assert default_storage.exists('defaultf_150.jpg')


def test_admin_user_list_shows_join_date_newest_first(client):
    admin = make_user('boss', is_staff=True, is_superuser=True)
    make_user('first_signup', date_joined=timezone.now() - timezone.timedelta(days=30))
    make_user('latest_signup', date_joined=timezone.now())
    client.force_login(admin)

    html = client.get(reverse('admin:accounts_appuser_changelist')).content.decode()

    assert 'Date joined' in html and 'Last login' in html
    assert html.index('>latest_signup<') < html.index('>first_signup<')
