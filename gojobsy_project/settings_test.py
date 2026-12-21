"""Settings for the test suite: no real keys, email, network database or media folder."""
import os
import tempfile

os.environ['DJANGO_SECRET_KEY'] = 'test-only-key-' + 'x' * 50
os.environ.setdefault('DB_ENGINE', 'sqlite')  # CI sets DB_ENGINE=postgres (and DB_*) to test on Postgres

from .settings import *  # noqa: E402,F401,F403
from .settings import STORAGES  # noqa: E402

DEBUG = False
SECURE_SSL_REDIRECT = False

OPENAI_API_KEY = ''
OPENCAGE_API_KEY = ''

EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']  # fast; tests only
MEDIA_ROOT = tempfile.mkdtemp(prefix='gojobsy-test-media-')
STORAGES = {**STORAGES, 'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}}  # no collectstatic needed
MIDDLEWARE = [m for m in MIDDLEWARE if 'whitenoise' not in m]  # noqa: F405  (tests don't serve static files)
