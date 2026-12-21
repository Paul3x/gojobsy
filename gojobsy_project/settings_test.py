"""Settings for the test suite: no real keys, email, network database or media folder."""
import os
import tempfile

os.environ['DJANGO_SECRET_KEY'] = 'test-only-key-' + 'x' * 50
os.environ['DB_ENGINE'] = 'sqlite'

from .settings import *  # noqa: E402,F401,F403

DEBUG = False
SECURE_SSL_REDIRECT = False

OPENAI_API_KEY = ''
OPENCAGE_API_KEY = ''

EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']  # fast; tests only
MEDIA_ROOT = tempfile.mkdtemp(prefix='gojobsy-test-media-')
