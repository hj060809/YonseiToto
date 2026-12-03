#!/bin/sh
set -e

if [ "$TARGET" = "admin" ]; then
  echo "Running database migrations..."
  uv run --no-sync alembic upgrade head
  echo "Loading colleges, departments, and budget rules..."
  uv run --no-sync python -m libs.catalog.load
  PORT=${ADMIN_PORT:-4001}
else
  PORT=${CLIENT_PORT:-4000}
fi

exec uv run --no-sync uvicorn "apps.$TARGET.main:app" --host 0.0.0.0 --port "$PORT"
