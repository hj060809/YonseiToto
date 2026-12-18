#!/bin/sh
set -e

if [ "$TARGET" = "admin" ]; then
  echo "Running database migrations..."
  uv run --no-sync alembic upgrade head
  PORT=${ADMIN_PORT:-4001}
  MODULE=apps.admin.main
else
  PORT=${CLIENT_PORT:-4000}
  MODULE=apps.client.main
fi

exec uv run --no-sync uvicorn "$MODULE:app" --host 0.0.0.0 --port "$PORT"
