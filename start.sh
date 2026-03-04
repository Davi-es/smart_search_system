#!/usr/bin/env bash
set -e

echo "Applying database migrations..."
flask --app app:create_app db upgrade

echo "Starting Gunicorn..."
exec gunicorn "app:create_app()" --bind 0.0.0.0:${PORT:-10000}
