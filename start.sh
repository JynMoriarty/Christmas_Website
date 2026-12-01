#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export DJANGO_ENV=production
export UV_PROJECT_ENVIRONMENT="$PWD/.venv"
: "${PORT:?Render doit fournir le port applicatif PORT}"

uv run --no-sync python -m config.storage
uv run --no-sync python manage.py migrate --noinput

# Django traite le marqueur HTTPS du proxy. Remplacer les arguments et la
# liste de confiance génériques que Render injecte pour Gunicorn.
unset GUNICORN_CMD_ARGS
exec .venv/bin/gunicorn config.wsgi:application \
    --bind "0.0.0.0:$PORT" --workers 1 --threads 1 \
    --forwarded-allow-ips "" --access-logfile -
