#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export DJANGO_ENV=production
export UV_PROJECT_ENVIRONMENT="$PWD/.venv"

uv sync --locked --no-dev
uv run --no-sync python manage.py collectstatic --noinput
