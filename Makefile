SHELL := /bin/bash
UV ?= uv
COMPOSE ?= docker.exe compose
API := apps/api
WEB := apps/web
RENDERER := apps/renderer
GPU := apps/gpu

.PHONY: up up-publish up-llm down logs test test-gpu e2e smoke backup restore schema migrate fmt lint

up:
	$(COMPOSE) up -d --build

up-publish:
	$(COMPOSE) --profile publish up -d --build

up-llm:
	$(COMPOSE) --profile local-llm up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=200

test:
	cd $(API) && $(UV) run pytest && $(UV) run ruff check . && $(UV) run ruff format --check . && $(UV) run mypy
	cd $(WEB) && npx tsc -b --noEmit && npm run lint && npm run build
	cd $(RENDERER) && npx tsc --noEmit && npm run typecheck:server
	cd $(GPU) && $(UV) run pytest && $(UV) run ruff check .

test-gpu:
	flock /tmp/kural-gpu.lock bash -c 'cd $(API) && $(UV) run pytest -m gpu ../../tests/gpu tests/gpu -q'

e2e:
	cd $(API) && $(UV) run pytest ../../tests/e2e -m e2e -p no:cacheprovider

smoke:
	cd $(WEB) && npx playwright test e2e/studio.spec.ts

backup:
	bash scripts/backup.sh

restore:
	bash scripts/restore.sh $(ARCHIVE)

schema:
	cd $(API) && $(UV) run python -m kural.reel.export_schema

migrate:
	$(COMPOSE) exec -T api alembic upgrade head

fmt:
	cd $(API) && $(UV) run ruff check --fix . && $(UV) run ruff format .
	cd $(WEB) && npx eslint . --fix

lint:
	cd $(API) && $(UV) run ruff check . && $(UV) run ruff format --check . && $(UV) run mypy
	cd $(WEB) && npm run lint && npm run typecheck
