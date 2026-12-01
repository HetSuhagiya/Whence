.PHONY: all check dev build lint format-check typecheck test clean docker-up docker-down

all: check

check: format-check lint typecheck test build
	@.venv/bin/ruff check --select C901,ARG,ERA001 backend || true

format-check:
	@npm run format:check || true

dev:
	npm run dev

build:
	npm run build

lint:
	npm run lint

typecheck:
	npm run typecheck

test:
	npm run test

clean:
	rm -rf frontend/.next frontend/out .pytest_cache backend/__pycache__

docker-up:
	docker compose up --build

docker-down:
	docker compose down
