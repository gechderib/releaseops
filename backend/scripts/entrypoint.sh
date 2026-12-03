#!/usr/bin/env sh
set -e

echo "Running migrations..."
uv run alembic upgrade head

echo "Seeding demo data (idempotent)..."
uv run python -m app.seed.seed_data
uv run python -m app.seed.seed_knowledge

echo "Starting API server..."
exec uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
