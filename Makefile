.PHONY: dev up down seed test lint typecheck eval eval-mock

up:
	docker compose up --build

down:
	docker compose down

dev:
	docker compose up --build

seed:
	docker compose run --rm api python -m app.seed

test:
	docker compose run --rm api pytest

lint:
	docker compose run --rm api ruff check .

typecheck:
	docker compose run --rm api mypy app

eval-mock:
	docker compose run --rm api python -m eval.run_mock

eval:
	docker compose run --rm api python -m eval.full

schemas:
	docker compose run --rm api python -m scripts.export_schemas

index:
	docker compose run --rm api python -m app.index

eval-retrieval:
	docker compose run --rm api python -m eval.retrieval

