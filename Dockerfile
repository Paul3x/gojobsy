# Base image: Debian Linux with Python 3.12 already installed
FROM python:3.12-slim

# Python and pip behaviour inside the container
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# All following commands run in /app (created if missing)
WORKDIR /app

# Dependencies first: this slow layer is reused until requirements.txt changes
COPY requirements.txt .
RUN pip install -r requirements.txt

# Unprivileged user to run the app, and the only folder it may write to
RUN useradd --create-home --uid 1000 appuser \
 && mkdir -p /app/data/media \
 && chown -R appuser:appuser /app/data

# Writable data lives in /app/data (mount a volume there so it survives the container)
ENV SQLITE_PATH=/app/data/db.sqlite3 \
    MEDIA_ROOT=/app/data/media \
    AI_LOG_FILE=/app/data/saved_user_inputs.jsonl

# The code: changes most often, so it comes last
COPY . .

# Gather CSS/JS into /app/staticfiles. Settings need a secret key to load; this one exists only for this step.
RUN DJANGO_SECRET_KEY=collectstatic-only-not-a-real-secret-key-0123456789abcdef \
    python manage.py collectstatic --noinput

USER appuser

# Documents the port Gunicorn listens on (publishing it is done with "docker run -p")
EXPOSE 8000

# Runs when a container starts: Gunicorn serving Django on all interfaces, port 8000
CMD ["gunicorn", "gojobsy_project.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]
