---
paths:
  - "backend/**"
---

# Django rules

The backend is Django 6.1 with Django Ninja for the JSON API, django-allauth in headless mode for accounts, PostgreSQL
and Celery with Redis. General Python rules are in [`python.md`](python.md).

## Layout

```text
backend/
├── config/       # settings, env readers, root URLs, the NinjaAPI instance, the Celery app
├── catalog/      # works, editions, files, sources, rights status per country
├── ingest/       # one connector per legal source + Celery tasks (no models of its own yet)
├── inspector/    # opens files nobody has checked: standard library only, no Django, no network
├── irc_client/   # connections to IRC networks; other apps hear about them with a handler in IRC_HANDLERS
├── accounts/     # the email-based User model and preferences
├── library/      # personal shelf: downloaded, to read, alerts
└── tests/        # pytest suite, mirroring the apps
```

- An app owns its models, admin, API router (`<app>/api.py`, a Ninja `Router` added in `config/api.py`), services and
  tasks. Don't reach into another app's internals: call its services.
- Business logic goes in plain functions (`<app>/services.py`, or a focused module such as `catalog/rights.py`), not
  in views, serializers, signals or `save()`. Endpoints and tasks stay thin: parse, call a service, return.
- No signals for business logic: they hide control flow. Call the service explicitly.

## Models and migrations

- `AUTH_USER_MODEL` is `accounts.User`, identified by email with no username. Refer to it with
  `settings.AUTH_USER_MODEL` in relations and `get_user_model()` in code.
- Every model has a `__str__` and a docstring. Use `TextChoices` for states (`free` / `copyrighted` / `unknown`), never
  bare strings.
- Name constraints and indexes explicitly. Put data integrity in the database (`UniqueConstraint`, `CheckConstraint`,
  `on_delete`) and not only in Python.
- Generate migrations with `make migrations`; never hand-edit a generated one that is already committed. Data
  migrations are written by hand and must be reversible (or say why not). The Stop hook fails a turn that changes
  models without a migration.
- PostgreSQL features (`pg_trgm`, `unaccent`, `SearchVector`, GIN indexes) are welcome: PostgreSQL is the only
  supported database. Enable extensions in a migration (`TrigramExtension`, `UnaccentExtension`).
- Watch query counts: use `select_related`/`prefetch_related` in list endpoints and assert the count in tests
  (`django_assert_num_queries`).

## API (Django Ninja)

- Endpoints live under `/api/`. Input and output are Ninja `Schema` classes, never raw dicts or model instances, so
  the OpenAPI schema stays exact. Every endpoint declares `response=`.
- The OpenAPI schema is the contract with the web app. After changing an endpoint, run `make api-types` and commit
  the regenerated `web/src/lib/api/openapi.json` and `schema.d.ts` in the same commit.
- Paginate list endpoints. Return `404` for a missing object, `422` for invalid input (Ninja's default), never `200`
  with an error body.
- Authentication uses Django session cookies shared with the web app; unsafe methods need the CSRF token. Don't add
  JWT for the browser.
- Availability is always computed for a country. An endpoint that returns a download link takes the country into
  account and offers it only when the rights status is `free` (see [`sources-and-rights.md`](sources-and-rights.md)).

## Accounts (allauth headless)

- allauth serves its JSON API under `/_allauth/`; Next.js renders every screen. Don't write Django templates for
  account pages.
- Ask for the minimum data (email and password). Deleting an account deletes the user's library and alerts too
  (GDPR); test it.

## Celery tasks

- Tasks live in `<app>/tasks.py`, are small wrappers around services, and take IDs, not model instances.
- Tasks must be idempotent: a retried or duplicated run leaves the same state. Ingest upserts by source identifier.
- Set `time_limit` and explicit retries with backoff for network work. Respect each source's rate limits.

## Settings

- Every environment-dependent value comes from the environment through `config/env.py`, with a development default
  only when it is safe. Required secrets have no default outside `DEBUG`.
- Document a new variable in `.env.example` in the same commit.
- Django 6.1 deprecations matter: email uses `MAILERS`, not `EMAIL_BACKEND`. Run the tests with `-W error` before
  bumping Django.
