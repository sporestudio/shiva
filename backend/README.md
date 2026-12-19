# Backend

Django 6.1 project: the JSON API (Django Ninja, under `/api/`), accounts (django-allauth headless, under
`/_allauth/`), the catalog index in PostgreSQL and the Celery workers that ingest the legal sources.

Run everything from the repository root with `make` (see [development](../docs/development.md)). Conventions are in
[`.claude/rules/python.md`](../.claude/rules/python.md) and [`.claude/rules/django.md`](../.claude/rules/django.md).
