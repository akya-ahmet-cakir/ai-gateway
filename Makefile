.PHONY: install run test lint typecheck audit lock compose-up

install:
	uv sync --all-groups

run:
	uv run uvicorn aymon_ai.main:app --reload

test:
	uv run pytest

lint:
	uv run ruff check .

typecheck:
	uv run mypy src

audit:
	uv run bandit -q -r src && uv run pip-audit

lock:
	uv lock

compose-up:
	docker compose up --build

