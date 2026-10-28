.PHONY: install backend frontend test lint pgtest bench docker

install:
	cd backend && python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
	cd frontend && npm ci

backend:
	cd backend && .venv/bin/uvicorn kensa.api.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

test:
	cd backend && .venv/bin/pytest

pgtest:
	cd backend && KENSA_TEST_POSTGRES_URL=$${KENSA_TEST_POSTGRES_URL:-postgresql+psycopg://kensa:kensa@localhost:5432/kensa_test} .venv/bin/pytest tests/test_pgvector.py

lint:
	cd backend && .venv/bin/ruff check . && .venv/bin/mypy kensa
	cd frontend && npm run lint && npm run typecheck

bench:
	cd backend && .venv/bin/python -m kensa.cli run --pipelines baseline improved --out ../docs/results/local

docker:
	docker compose up --build
