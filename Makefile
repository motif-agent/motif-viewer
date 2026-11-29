.PHONY: lint typecheck test quality build

lint:
	uv run ruff check src tests
	uv run ruff format --check src tests

typecheck:
	uv run mypy

test:
	uv run pytest --cov=motif.viewer --cov-branch --cov-report=term --cov-fail-under=90

quality: lint typecheck test

build:
	uv build
