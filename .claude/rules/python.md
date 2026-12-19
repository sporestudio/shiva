---
paths:
  - "**/*.py"
  - "backend/pyproject.toml"
  - "backend/poetry.lock"
  - "ruff.toml"
  - ".python-version"
---

# Python rules

Python lives in two places:

1. **The backend** (`backend/`): a Poetry project (`package-mode = false`) with its virtualenv in `backend/.venv/`
   (`backend/poetry.toml`). It also holds the dev toolchain: Ruff, mypy, pytest and pre-commit. Django-specific rules
   are in [`django.md`](django.md).
2. **Claude Code hooks** (`.claude/hooks/`): standalone scripts, standard library only, so they run without the venv.

## Environment

- Python 3.12.7, pinned in `.python-version` (pyenv). `backend/pyproject.toml` allows `>=3.12,<3.15` because Django
  6.1 needs 3.12; don't widen or narrow it without a reason.
- Run tools through the venv: `make ...` or `backend/.venv/bin/<tool>`. Never `pip install` into `.venv/`, never the
  system `python` for `manage.py`.
- **Pitfall:** the author's shell exports `VIRTUAL_ENV` pointing at the pyenv interpreter. Poetry then installs into
  pyenv instead of `backend/.venv/`. Always run it as `env -u VIRTUAL_ENV poetry --project backend ...`; the Bash guard
  denies a bare `poetry` while that variable points elsewhere. Use `--project`, not `-C`: with `-C` the scripts in
  `.venv/bin/` get a relative interpreter path that only works from `backend/`.

## Dependencies

- Add runtime packages with `env -u VIRTUAL_ENV poetry --project backend add <pkg>@<constraint>` and dev tools with
  `--group dev`. Commit `pyproject.toml` and `poetry.lock` together; never edit `poetry.lock` by hand.
- Ruff and mypy run as local pre-commit hooks from `backend/.venv`, so `backend/pyproject.toml` is the only place
  where their versions are set. Don't add remote hooks for them.
- Before adding a dependency, check that the standard library or Django doesn't already do the job, and that the
  package is maintained and typed (or has stubs). Untyped packages need a `[[tool.mypy.overrides]]` entry with a
  comment.

## The strict standard

Applies to every Python file in the repository, the hooks included.

- **Ruff** with `select = ["ALL"]`, configured once in the root `ruff.toml`. Ignore only rules that conflict with the
  formatter or with each other, or that contradict a project decision, each one with a comment saying why. No blanket
  `# noqa`; a per-line `# noqa: <RULE>` needs a reason in the same comment.
- `ruff format` is the formatter, with 120-character lines. Don't hand-format against it.
- **mypy** in `strict` mode with the django-stubs and pydantic plugins (`backend/pyproject.toml`). mypy, not Pyright,
  because the django-stubs plugin understands the ORM. A `# type: ignore[<code>]` needs the error code and a reason.
- Type hints on every function, tests included. No `Any` leaking through public functions. Prefer
  `dataclass(frozen=True)`, `TypedDict` or a Ninja `Schema` over loose dicts for structured data.
- Google-style docstrings on every public module, class and function.
- Start modules with `from __future__ import annotations`. Imports used only for typing go under `TYPE_CHECKING`,
  except in Ninja API modules and model modules, which read annotations at runtime (Ruff is configured for both).
- No side effects at import time. Catch specific exceptions only, and never silence one without a comment.
- Never log or print secrets or personal data (passwords, tokens, email addresses), not even at debug level.
- Configuration comes from environment variables read in `config/settings.py` through `config/env.py`, never from
  hard-coded values.

## Tests

- pytest with pytest-django. Tests live in `backend/tests/`, mirroring the apps (`tests/catalog/`, ...).
- Coverage at or above 90 % (`fail_under` in `backend/pyproject.toml`); `make test` fails below it.
- Test behaviour through the public interface: API endpoints through the test client, tasks by calling them, the
  rights engine with table-driven cases. Mock only the network edge (source APIs, mail), never the ORM.
- Tests that touch the database are marked `@pytest.mark.django_db`. They need `make services` running.
- Name tests after the behaviour: `test_unknown_rights_are_not_downloadable`, not `test_rights_2`.

## Hooks in `.claude/hooks/`

- Standard library only. Start executable scripts with `#!/usr/bin/env python3`; shared helpers go in `hookio.py`.
- Hooks read their JSON input from stdin and must be fast: they run on every matching tool call.
- A hook that cannot run its check (missing venv, timeout) passes silently. It must never block work because of its
  own failure.
