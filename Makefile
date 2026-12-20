# Entry point for every common task. Run `make help` for the list.
# `env -u VIRTUAL_ENV` stops Poetry from installing into an activated pyenv
# interpreter instead of backend/.venv (see .claude/rules/python.md). With
# `-C backend` the scripts in .venv/bin would get a relative interpreter path
# that only works from backend/, so Poetry gets `--project` instead.
POETRY  := env -u VIRTUAL_ENV poetry --project backend
VENV    := backend/.venv/bin
PNPM    := pnpm -C web
MANAGE  := cd backend && .venv/bin/python manage.py
# Where the web app listens. Not 3000, the default of many other tools. Django
# has to know it, to trust its forms and to build the links of the emails.
WEB_PORT ?= 3001

.PHONY: help setup dev services services-stop site site-stop backend web worker migrations migrate seed unseed ingest recheck irc api-types lint typecheck test check

help: ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-14s %s\n", $$1, $$2}'

setup: ## Create .env, install backend and web dependencies, install the Git hooks
	@test -f .env || cp .env.example .env
	$(POETRY) install
	$(PNPM) install
	$(VENV)/pre-commit install

dev: services migrate ## Start everything: services, migrations, Django and Next.js (Ctrl+C stops the last two)
	@$(MAKE) --no-print-directory -j2 backend web

services: ## Start PostgreSQL, Redis and the mailbox, and wait until they are healthy
	docker compose up -d --wait

services-stop: ## Stop PostgreSQL, Redis and the mailbox (the emails are lost, the data is kept)
	docker compose stop

# The containers write the books as the user who runs them.
site site-stop: export APP_UID := $(shell id -u)
site site-stop: export APP_GID := $(shell id -g)
site: ## Build the images and run the whole site in containers, on the same ports as make dev
	@mkdir -p backend/media  # or Docker creates it, owned by root
	docker compose --profile site up --build --detach --wait

site-stop: ## Stop the containers of the site, and leave PostgreSQL, Redis and the mailbox
	docker compose --profile site rm --stop --force migrate api worker inspector scheduler web

backend: ## Run the Django development server on :8000
	cd backend && WEB_ORIGIN=http://localhost:$(WEB_PORT) .venv/bin/python manage.py runserver

web: ## Run the Next.js development server on :3001, or on WEB_PORT
	$(PNPM) dev --port $(WEB_PORT)

worker: ## Run a Celery worker with the beat scheduler
	cd backend && .venv/bin/celery -A config worker --beat --loglevel=info

migrations: ## Create migrations for model changes
	$(MANAGE) makemigrations

migrate: ## Apply migrations
	$(MANAGE) migrate

seed: ## Load a small sample catalog with made-up files (development only)
	$(MANAGE) seed_catalog

unseed: ## Delete the sample catalog, with its places in the personal libraries
	$(MANAGE) seed_catalog --remove

FILES ?= 100
ingest: ## Read the Project Gutenberg catalog and copy its FILES=100 most read free books
	$(MANAGE) ingest_gutenberg --files $(FILES)

recheck: ## Check again the FILES=100 stored files that were checked longest ago, and hide the bad ones
	$(MANAGE) recheck_files --files $(FILES)

irc: ## Connect to the IRC networks of the .env file and stay (Ctrl+C leaves)
	$(MANAGE) run_irc

api-types: ## Export the OpenAPI schema and regenerate the web's API types
	$(MANAGE) export_openapi_schema --api config.api.api --indent 2 --output ../web/src/lib/api/openapi.json
	$(PNPM) api:types

lint: ## Run every pre-commit hook on every file
	$(VENV)/pre-commit run --all-files

typecheck: ## Type-check the backend (mypy) and the web (tsc)
	cd backend && .venv/bin/mypy .
	$(PNPM) typecheck

test: ## Run backend tests (with coverage) and web tests; needs `make services`
	cd backend && .venv/bin/pytest -W error
	$(PNPM) test

check: lint typecheck test ## Everything CI would run
