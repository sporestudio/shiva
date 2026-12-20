# AGENTS.md

Instructions for AI coding agents (Claude Code, Cursor, and similar) working on this repository. They cover the
project's goals, its legal ground rules, the conventions the code follows, and the expected way of working.
`CLAUDE.md` imports this file.

Documentation for humans lives in [`docs/`](docs/README.md). This file links to it instead of repeating it.

Claude Code also loads the path-scoped rules in [`.claude/rules/`](.claude/rules/) when it works on matching files.
They add detail to this file; when they disagree, this file wins and the rule must be fixed. Hooks in
[`.claude/hooks/`](.claude/hooks/) enforce some rules automatically (see
[Development: Claude Code](docs/development.md#claude-code)). When a hook blocks something, follow its message; do not
work around it.

**Language:** everything in the repository is written in English: code, comments, UI copy, documentation, commit
messages and PR descriptions. No Spanish anywhere, except the brand name *La planta de Shiva*. The author may talk to
you in Spanish; reply in the language you are addressed in.

## Project

**La planta de Shiva** (slogan: *Be free to read*) is a website, and later a mobile app, to find any book and download
the ones that are legally free. A search runs across several legal catalogs at once and shows one record per work.
Each book takes one of three paths:

1. **Free** (public domain or open licence in the visitor's country): download in the chosen format, no account
   needed.
2. **In copyright:** no download; the site shows how to borrow it from a public library.
3. **Buy or wait:** links to bookshops, or an email alert when the book becomes free.

An optional account keeps a personal library (downloaded, to read, alerts) and preferences. The first version is
download only, with no built-in reader. The full product brief, with screens and copy, is in
[`docs/brief.md`](docs/brief.md).

**Current status:** every screen of the first version works with the real catalog of Project Gutenberg. There is no
release until everything works. The site runs in containers (`make site`), but its books still live on a local disk. The
next steps are their storage and more sources. Steps and open items are tracked in
[`docs/roadmap.md`](docs/roadmap.md). Keep that page and this section up to date when the status changes.

## Legal ground rules

These are not style preferences: breaking them can expose the author to criminal liability (Spanish Criminal Code,
art. 270.2). Details are in [`.claude/rules/sources-and-rights.md`](.claude/rules/sources-and-rights.md).

- **Legal catalogs only.** Never use, link to, proxy, scrape or test against shadow libraries (Anna's Archive,
  Z-Library, LibGen, Sci-Hub and similar), not even as an intermediary.
- **Only `free` is downloadable.** Rights are computed per edition and per country. Anything that cannot be verified
  is `unknown`, and `unknown` is never downloadable. Translators and illustrators have rights of their own.
- **Respect each source's terms:** rate limits, User-Agent with contact, bulk dumps instead of live queries, no
  hotlinking of Project Gutenberg files, no ads that shift a source's bandwidth costs.
- **Our own index.** Searches run against our PostgreSQL index, built by a nightly ingest; never against the sources
  in real time.
- **Files are checked before they are stored** (`ingest/quarantine.py`). Never open one outside `inspector/`, nor store
  one by another way.
- **Takedowns work immediately**, without a deploy.
- **GDPR:** minimum personal data; deleting an account deletes its data.

When a case is not covered, choose the option that offers less, and ask. Run the `legal-reviewer` agent before a PR
that touches ingest, rights, downloads or accounts.

## Repository map

```text
shiva/
├── AGENTS.md                 # This file
├── CLAUDE.md                 # Imports AGENTS.md for Claude Code
├── .claude/                  # Claude Code: settings, hooks, agents, path-scoped rules
├── README.md                 # Public landing page
├── LICENSE                   # GNU AGPL 3.0
├── CONTRIBUTING.md           # How people outside the project take part
├── CODE_OF_CONDUCT.md        # Contributor Covenant 3.0
├── SECURITY.md               # How to report a vulnerability, and what is in scope
├── Makefile                  # Entry point for every common task
├── docker-compose.yml        # PostgreSQL 18, Redis 8 and a mailbox; with the profile `site`, the whole site
├── .env.example              # Every environment variable, with development values
├── ruff.toml                 # Python lint rules for the whole repository
├── .pre-commit-config.yaml   # Git hooks
├── .python-version           # 3.12.7 (pyenv)
├── docs/                     # Documentation (index: docs/README.md)
│   └── sources/              # One page per legal catalog, with its terms
├── backend/                  # Django 6.1 + Django Ninja (Poetry project, .venv inside)
│   ├── Dockerfile            # One image for the API, the worker, the scheduler, the migrations and IRC
│   ├── config/               # settings, env readers, URLs, NinjaAPI, Celery app, health checks, Gunicorn
│   ├── catalog/              # works, editions, files, sources, rights per country
│   ├── ingest/               # one connector per legal source + Celery tasks, quarantine, VirusTotal
│   ├── inspector/            # opens the files nobody has checked; standard library only, no Django
│   ├── irc_client/           # connections to IRC networks, and the events they bring
│   ├── accounts/             # email-based User model and preferences
│   ├── library/              # personal library and alerts
│   └── tests/                # pytest suite, mirroring the apps
└── web/                      # Next.js 16 + TypeScript (pnpm)
    ├── AGENTS.md             # Written by Next.js: read it before touching web/
    ├── Dockerfile            # The image of the web app
    └── src/
        ├── proxy.ts          # Sends /api and /_allauth to the backend
        ├── app/              # App Router pages, layout, global tokens
        └── lib/api/          # Typed API client and generated OpenAPI types
```

Planned, not created yet: `converter/` (Calibre service, step 8 of the roadmap). Don't create folders for future
needs before the story that needs them.

## Stack

| Component | Version | Notes |
| --- | --- | --- |
| Python | 3.12.7 | pyenv; Poetry 2 with `.venv` in `backend/` |
| Django | 6.1 | With Django Ninja 1.8 (API) and django-allauth 65 headless (accounts) |
| PostgreSQL | 18 | Only supported database; full-text search, `pg_trgm`, `unaccent` |
| Celery / Redis | 5.7 / 8.6 | Nightly ingest, rights calculation, conversions |
| Gunicorn / WhiteNoise | 27 / 6.12 | Only in containers: they serve the API and the styles of the admin site |
| irc | 20.5 | Client of IRC; only `irc_client/connection.py` imports it |
| Node.js / pnpm | 26 / 12 | |
| Next.js / React | 16.5 / 19.3 | App Router, server rendering for book pages |
| TypeScript | 5 | Strict, plus `noUncheckedIndexedAccess` |
| Styling | CSS Modules | Design tokens as custom properties in `web/src/app/globals.css` |

The reasons for each choice, and what was given up, are in [`docs/design-decisions.md`](docs/design-decisions.md).
Before pinning or bumping a version, check that it is still supported and read its release notes for deprecations
(Django 6.1 already replaced `EMAIL_BACKEND` with `MAILERS`).

## Environment and commands

- **Host:** Arch Linux with the fish shell. The Makefile and the docs use POSIX shell syntax.
- **Poetry pitfall:** the shell exports `VIRTUAL_ENV` pointing at pyenv. Always run Poetry as
  `env -u VIRTUAL_ENV poetry --project backend ...` or through `make`. The Bash guard denies a bare `poetry`.
- **pnpm only** for the web app (`pnpm -C web ...` or `make`). The Bash guard denies npm, npx and yarn.
- Run backend tools from the venv (`backend/.venv/bin/<tool>`) or through `make`, never the system Python.
- Settings come from `.env` (git-ignored, copied from `.env.example` by `make setup`). Never commit secrets.

| Task | Command (from the repository root) |
| --- | --- |
| Install everything and the Git hooks | `make setup` |
| Start everything: services, migrations, Django and Next.js | `make dev` |
| Start only PostgreSQL, Redis and the mailbox of development | `make services` |
| Build the images and run the whole site in containers / stop it | `make site` / `make site-stop` |
| Run Django / Next.js / a Celery worker | `make backend` / `make web` / `make worker` |
| Create / apply migrations | `make migrations` / `make migrate` |
| Load / delete a small sample catalog with made-up files | `make seed` / `make unseed` |
| Read the Project Gutenberg catalog and copy its most read free books | `make ingest FILES=100` |
| Check the stored files again, and hide the bad ones | `make recheck FILES=100` |
| Stay connected to the IRC networks of the `.env` file | `make irc` |
| Regenerate the web's API types | `make api-types` |
| All pre-commit hooks on every file | `make lint` |
| Type-check backend and web | `make typecheck` |
| Backend and web tests | `make test` |
| Lint, type-check and test | `make check` |

**Ask before** running `docker compose down -v`, deleting volumes, or anything else that destroys local data.

## Code quality

- pre-commit runs on every commit: standard checks, yamllint, markdownlint, Ruff, mypy, Prettier, ESLint, and
  Conventional Commits on the message. **Never use `--no-verify`.**
- **Python:** Ruff with every rule, Google-style docstrings, mypy strict with django-stubs, pytest with at least 90 %
  coverage. See [`python.md`](.claude/rules/python.md) and [`django.md`](.claude/rules/django.md).
- **TypeScript:** strict compiler options, typescript-eslint `strictTypeChecked`, Prettier, Vitest with Testing
  Library. See [`typescript.md`](.claude/rules/typescript.md) and [`css.md`](.claude/rules/css.md).
- **Markdown** follows `.markdownlint.yml` (160-character lines); **YAML** follows `.yamllint.yml`.
- Generated files are never edited by hand: `poetry.lock`, `pnpm-lock.yaml`, migrations once committed,
  `web/src/lib/api/openapi.json` and `schema.d.ts`.

### Definition of done

- [ ] `make check` passes (lint, types, tests, coverage at or above 90 %)
- [ ] New behaviour has tests through the public interface; bugs get a regression test first
- [ ] Model changes have their migration; API changes have regenerated types (`make api-types`)
- [ ] UI changes meet the accessibility rules and use the design tokens
- [ ] The docs listed in [Documentation](#documentation) are updated in the same branch
- [ ] For ingest, rights, downloads or accounts: the `legal-reviewer` agent reports nothing blocking

Report the results as they came out. If a step was skipped or failed, say so.

## Documentation

Keep the docs in sync with the code, in the same branch as the change:

| When you change | Update |
| --- | --- |
| A technical choice with trade-offs | Add an entry to `docs/design-decisions.md` |
| A version or the stack | `AGENTS.md` (Stack), `README.md`, `docs/development.md` if requirements change |
| A make target or the setup | `docs/development.md` and the command table in this file |
| The Git workflow or what a contribution needs | `docs/development.md` and `CONTRIBUTING.md` |
| An environment variable | `.env.example` |
| A source, or its terms | `docs/sources/<source>.md` and its row in `docs/sources/README.md` |
| A rights rule or a country table | `.claude/rules/sources-and-rights.md` and the tests |
| Project status or open items | `docs/roadmap.md` and the status in this file |
| A hook, agent or rule | `docs/development.md#claude-code` |

`docs/brief.md` records the product as briefed. Don't rewrite it to match the code: record departures in
`docs/design-decisions.md`. Before every milestone tag, run the `docs-reviewer` agent.

## Git workflow

Full rules in [`docs/development.md`](docs/development.md#git-workflow).

- **Never squash.** PRs are merged with merge commits.
- **Branches:** `main` holds releases; `dev` integrates finished work and is the default branch. Topic branches start
  from `dev`, named `<type>/<issue>-<slug>` (for example `feat/12-gutenberg-connector`).
- **Commits:** Conventional Commits with `feat`, `fix`, `chore`, `docs`, `refactor`, `test` or `ci`; the description
  in English, capitalized, imperative (`feat: Add the rights engine for Spain`), first line under 72 characters. A
  commit-msg hook checks the format; PR titles follow it too.
- **Pull requests:** one topic per PR, into `dev`, small and frequent. Stack dependent branches and merge them in
  order.
- **Who merges:** the author opens and merges the PRs. Do not merge them yourself. When asked, provide a
  ready-to-paste PR description.
- **History:** never force-push `main` or `dev`; never move or delete tags. Before pushing, check that the branch's PR
  is not already merged; a merged branch is never reused.

## How to work on a task

1. **Understand before typing.** For a new feature or a large change, first list what it must do, the models or
   endpoints it touches and the tests that prove it. Discuss the design decisions before writing code.
2. **Follow the existing patterns.** Read the neighbouring code and copy its structure and style.
3. **Explain the why, not just the what.** When you choose an approach, say what it solves and what it costs.
4. **Show the trade-offs.** When there are two valid options, present both with their pros and cons, and recommend
   one with a reason.
5. **Anticipate pitfalls.** Mention known traps before they become bugs: a page cached without varying by country, a
   translator's rights forgotten, an N+1 query in a list endpoint, a Next.js API that changed in version 16.
6. **Do not add speculative complexity.** No structure for needs the project does not have yet. Technical debt
   disguised as professionalism is still debt.
7. **Verify for real.** A change is done when it works when run (tests, the dev server, the API) and passes the
   definition of done, not when it passes lint.
8. **Correct your mistakes openly.** If an earlier suggestion turns out to be wrong or suboptimal, say so plainly and
   propose the fix.

## References

Project docs: [index](docs/README.md) · [brief](docs/brief.md) · [design decisions](docs/design-decisions.md) ·
[development](docs/development.md) · [roadmap](docs/roadmap.md) · [sources](docs/sources/README.md)

External:

- [Django 6.1 documentation](https://docs.djangoproject.com/en/6.1/)
- [Django Ninja](https://django-ninja.dev/)
- [django-allauth headless](https://docs.allauth.org/en/latest/headless/index.html)
- [Celery](https://docs.celeryq.dev/en/stable/)
- [PostgreSQL full-text search](https://www.postgresql.org/docs/18/textsearch.html)
- Next.js: the docs bundled in `web/node_modules/next/dist/docs/` match the installed version
- [openapi-typescript and openapi-fetch](https://openapi-ts.dev/)
- [Project Gutenberg terms of use](https://gutenberg.org/policy/terms_of_use)
- [Open Library API](https://openlibrary.org/developers/api)
- [Internet Archive developers](https://archive.org/developers/)
