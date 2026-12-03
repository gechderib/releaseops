.PHONY: up down build logs migrate seed seed-knowledge test lint demo backend-shell frontend-shell

up:
	docker compose up

build:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f

migrate:
	cd backend && uv run alembic upgrade head

seed:
	cd backend && uv run python -m app.seed.seed_data

seed-knowledge:
	cd backend && uv run python -m app.seed.seed_knowledge

test:
	cd backend && uv run pytest

lint:
	cd backend && uv run ruff check app tests scripts migrations

demo:
	cd backend && uv run python scripts/send_sample_webhook.py

backend-shell:
	docker compose exec backend bash

frontend-shell:
	docker compose exec frontend sh
