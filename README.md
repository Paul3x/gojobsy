# GoJobsy

A local services marketplace. People post jobs or search for nearby providers; providers browse job requests in their area and message customers directly.

## Features

- **AI job matching**: describe what you need in plain words ("my sink is leaking") and the OpenAI API maps it to the right service category using structured outputs
- **Location search**: search around any postal code (prefilled from your address or IP), with distances in miles or km depending on the country
- **Job requests**: post jobs with dates, recurrence and transportation needs; providers mark interest
- **Profiles and reviews**: star ratings, helpful votes, provider services and transportation details
- **Messaging**: one conversation per pair of users, with read receipts
- **Security**: per-user data access checks, rate limits on AI searches and failed logins, production HTTPS settings

## Tech stack

- **Backend:** Python, Django
- **Frontend:** Django templates, Bootstrap 5, custom CSS
- **AI:** OpenAI API (structured outputs)
- **Geo:** OpenCage geocoding, Nominatim postal lookup, geopy, django-countries
- **Database:** SQLite (local) → PostgreSQL
- **Testing:** pytest, pytest-django, ruff

### In progress

Docker and Docker Compose, PostgreSQL, Redis and Celery, GitHub Actions CI (pytest, ruff), Terraform on AWS (EC2, ECS Fargate, RDS, S3, SES).

## Running locally

Requires Python 3.12.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

cp .env.example .env              # then fill in the values
python manage.py migrate
python manage.py populate_job_types
python manage.py runserver
```

Generate a `DJANGO_SECRET_KEY` with:

```bash
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

Set `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` locally to print emails to the terminal instead of sending them.

## Tests

```bash
pip install -r requirements-dev.txt
pytest          # test suite (no .env needed; network, email and API keys are disabled)
ruff check .    # lint
```

## Project layout

| App | Purpose |
|---|---|
| `gojobsy` | Home page, AI search, base template, site-wide CSS |
| `accounts` | Users, profiles, reviews, email verification, login |
| `services` | Job categories, job requests, provider search |
| `locations` | Addresses, geocoding, distances, countries |
| `chat` | Conversations and messages |
| `ai_outsourced` | OpenAI job-type matching and the search feedback log |
