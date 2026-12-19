.PHONY: lint typecheck test quality build

lint:
	uv run ruff check src tests
	uv run ruff format --check src tests

typecheck:
	uv run mypy

test:
	uv run pytest --cov=tystio.viewer --cov-branch --cov-report=term --cov-fail-under=90

quality: lint typecheck test

build:
	uv build
