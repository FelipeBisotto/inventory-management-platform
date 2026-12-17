.PHONY: up down seed logs backend-install backend-test backend-lint frontend-install frontend-test frontend-lint check

up:            ## Start database, API and web app (http://localhost:8080)
	docker compose up --build -d db api web seed

down:          ## Stop everything
	docker compose down

seed:          ## Reload demo data from scratch
	docker compose run --rm seed python -m app.scripts.seed --reset

logs:
	docker compose logs -f api

backend-install:
	cd backend && uv sync

backend-test:  ## Needs PostgreSQL (TEST_DATABASE_URL), e.g. `docker compose up -d db`
	cd backend && uv run pytest --cov

backend-lint:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app

frontend-install:
	cd frontend && npm ci

frontend-test:
	cd frontend && npm test

frontend-lint:
	cd frontend && npm run lint && npm run format:check && npm run typecheck

check: backend-lint backend-test frontend-lint frontend-test
