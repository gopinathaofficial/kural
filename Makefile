SHELL := /bin/bash
UV ?= uv
COMPOSE ?= docker compose
API := apps/api
WEB := apps/web
RENDERER := apps/renderer

.PHONY: up down logs test e2e schema migrate fmt lint contracts

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=200

test:
	cd $(API) && $(UV) run pytest
	cd $(WEB) && npm run typecheck
	cd $(RENDERER) && npx tsc --noEmit && npm run typecheck:server

# Runs against a live `make up` stack. Needs DEEPSEEK_API_KEY or KURAL_FAKE_LLM=1.
e2e:
	cd $(API) && $(UV) run pytest ../../tests/e2e -m e2e -p no:cacheprovider

# Exports the ReelDoc JSON Schema (kural.reel.export_schema lands in M4).
schema:
	cd $(API) && $(UV) run python -m kural.reel.export_schema

contracts:
	cd $(API) && $(UV) run python ../../scripts/generate_contracts.py

migrate:
	$(COMPOSE) run --rm api alembic upgrade head

fmt:
	cd $(API) && $(UV) run ruff check --fix . && $(UV) run ruff format .
	cd $(WEB) && npx eslint . --fix

lint:
	cd $(API) && $(UV) run ruff check . && $(UV) run ruff format --check . && $(UV) run mypy
	cd $(WEB) && npm run lint && npm run typecheck
