#!/bin/sh
set -e

echo "Running database migrations..."
alembic upgrade head

if [ $# -eq 0 ]; then
    exec uvicorn app.presentation.app:create_app --factory --host 0.0.0.0 --port 8000
else
    exec "$@"
fi
