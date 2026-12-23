#!/bin/bash
# Runs on the server (as root, via Session Manager). Usage: deploy.sh <deploy-bucket>
# Fetches the deploy files, builds .env from Parameter Store, pulls the images and (re)starts the stack.
set -euo pipefail
BUCKET="$1"
cd /opt/gojobsy

aws s3 cp "s3://$BUCKET/app/" . --recursive --only-show-errors

# .env = non-secret settings + secrets; readable by root only
umask 077
{
  cat server.env
  aws ssm get-parameters-by-path --path /gojobsy/ --with-decryption \
    --query "Parameters[].[Name,Value]" --output text | sed -e 's#^/gojobsy/##' -e 's#\t#=#'
} > .env.new
mv .env.new .env
umask 022

# Upload volume (holds the AI log; uploads themselves are in S3)
docker volume inspect gojobsy-data >/dev/null 2>&1 || docker volume create gojobsy-data
APP_IMAGE=$(grep '^APP_IMAGE=' .env | cut -d= -f2-)

docker compose pull --quiet
docker run --rm --user root -v gojobsy-data:/app/data "$APP_IMAGE" \
  sh -c 'mkdir -p /app/data/media && chown -R appuser:appuser /app/data'
docker compose up -d --no-build --remove-orphans
docker compose run --rm --no-deps web python manage.py migrate --noinput
docker image prune -f >/dev/null
docker compose ps --format '{{.Service}}: {{.Status}}'
