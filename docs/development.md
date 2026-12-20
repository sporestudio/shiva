# Development

How to set up the project, the everyday commands, the Git workflow and the Claude Code setup.

## Requirements

| Tool | Version | Notes |
| --- | --- | --- |
| Python | 3.12.7 | Pinned in `.python-version` (pyenv) |
| Poetry | 2.x | Installed with pipx |
| Node.js | 26 | `web/.nvmrc` |
| pnpm | 12.x | `packageManager` in `web/package.json` |
| rsync | 3.x | Reads the mirror of Project Gutenberg |
| Docker + Compose | 29 / 5.x | Runs PostgreSQL, Redis and the mailbox |
| Docker Buildx | 0.17 or later | Only for `make site`, which builds the images. A package of its own in Arch Linux: `docker-buildx` |

The author's shell exports `VIRTUAL_ENV` pointing at the pyenv interpreter. Poetry would then install into pyenv
instead of `backend/.venv`, so the Makefile always runs it as `env -u VIRTUAL_ENV poetry`.

## First run

```sh
make setup      # .env from .env.example, Poetry and pnpm installs, Git hooks
make dev        # PostgreSQL, Redis and the mailbox in Docker, the migrations, Django and Next.js
make seed       # in another terminal: a small sample catalog, with made-up files
```

The site is at <http://localhost:3001> and the API at <http://localhost:8000/api/docs>. The web app shows nothing without
the API, so start both. For another port, use `make dev WEB_PORT=3005`: it also tells Django, which rejects the forms of
any other origin.

## Emails

Accounts need a confirmed address, so joining sends an email. In development, and in `make site`, every email goes to a
local mailbox ([Mailpit](https://mailpit.axllent.org/)) and never outside: read them at <http://localhost:8025>. They are
lost when it stops. Production needs a real server in the `SMTP_*` variables of `.env.example`, and does not start without
`SMTP_HOST`. To test it, run `python manage.py sendtestemail <address>`.

## Commands

Run `make help` for the full list.

| Task | Command |
| --- | --- |
| Install everything and the Git hooks | `make setup` |
| Start everything | `make dev` |
| Start / stop PostgreSQL, Redis and the mailbox | `make services` / `make services-stop` |
| Build the images and run the whole site in containers / stop it | `make site` / `make site-stop` |
| Run Django / Next.js / a Celery worker | `make backend` / `make web` / `make worker` |
| Create / apply migrations | `make migrations` / `make migrate` |
| Load / delete a small sample catalog with made-up files | `make seed` / `make unseed` |
| Read the Project Gutenberg catalog and copy its most read free books | `make ingest FILES=100` |
| Check the stored files again, and hide the bad ones | `make recheck FILES=100` |
| Stay connected to the IRC networks of the `.env` file | `make irc` |
| Regenerate the API types for the web | `make api-types` |
| All pre-commit hooks on every file | `make lint` |
| Type-check backend and web | `make typecheck` |
| Backend and web tests | `make test` |
| Everything CI would run | `make check` |

## Containers

`make site` builds the images and runs the whole site from them, on the same ports as `make dev` and with the same
database and books, so stop one before starting the other. Compose reads `.env` and replaces the addresses, which are
different inside its network. `make site-stop` leaves PostgreSQL, Redis and the mailbox running.

| Service | Image | Copies |
| --- | --- | --- |
| `migrate` | `shiva-backend` | One run before the others start |
| `api` | `shiva-backend` | Any number |
| `worker` | `shiva-backend` | Any number |
| `inspector` | `shiva-backend` | One |
| `scheduler` | `shiva-backend` | Exactly one |
| `irc` (profile `irc`) | `shiva-backend` | Exactly one |
| `web` | `shiva-web` | Any number |

- **Health:** the API answers `/health/live` while its process works and `/health/ready` when the database answers too. The
  web app answers `/health`, without asking the API.
- **Logs:** `docker compose --profile site logs --follow`.
- **IRC:** `docker compose --profile site --profile irc up --detach irc`, with the networks in `.env`.
- **Management commands:** `docker compose --profile site exec worker python manage.py <command>`. The worker is the one
  connected to the inspector.
- **Python:** the image uses the last patch of 3.12, for its security fixes, and not the 3.12.7 of `.python-version`.

## Checks of the files

Every book waits in a quarantine until it passes these checks, in order
([design decision 21](design-decisions.md#21-files-are-opened-in-a-container-without-network)):

1. **The file** is an EPUB from its first byte to its last one, and has only texts, styles, pictures and fonts, each with
   the content that its name says. Scripts, resources from outside, encryption and paths out of its folder are refused.
2. **The book** has the number and the language of the record of the catalog.
3. **VirusTotal**, with `VIRUSTOTAL_API_KEY` in `.env`: no antivirus program flags its SHA-256. A file that VirusTotal has
   never seen passes.

In containers, the `inspector` service does the first one. With `make ingest`, a process of your computer does. The reason
of a refusal is in the admin site (Editions, "file problem"), and the file is asked for again after a month. Every night,
the 100 files checked longest ago go through the same checks. One that does not pass is hidden, and is not fetched again:
only an admin can show it. Read its "file problem" first: without one, a takedown hid it.

**The public API of VirusTotal** (checked on 2026-12-20 in its
[documentation](https://docs.virustotal.com/reference/public-vs-premium-api)) allows 4 requests a minute, so 100 books take
25 minutes, and 500 a day. It "must not be used in commercial products or services", nor "in business workflows that do
not contribute new files", and the site contributes none. It is fine to try it in development; decide whether it covers
the public site before launch.

## Git workflow

- **Branches:** `main` holds releases; `dev` integrates finished work and is the default branch. Topic branches start
  from `dev` and are named `<type>/<issue>-<slug>`, with type `feat`, `fix`, `chore`, `ci` or `docs` (for example
  `feat/12-gutenberg-connector`).
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/) with `feat`, `fix`, `chore`, `docs`,
  `refactor`, `test` or `ci`. The description is in English, starts with a capital letter and uses the imperative
  (`feat: Add the Gutenberg catalog connector`). First line under 72 characters; add a body when the reason is not
  obvious. A commit-msg hook checks the format.
- **Pull requests:** one topic per PR, into `dev`, small and frequent. PR titles follow the commit format. Merge with
  merge commits; never squash or rebase-merge. The author merges.
- **History:** never force-push `main` or `dev`, never move or delete tags. Use `--force-with-lease` only on your own
  topic branch.
- **Milestones:** annotated tags on `main` (`v0.1.0`, ...), listed in the [roadmap](roadmap.md).

## CI

GitHub Actions runs on every PR and on `dev`. Both workflows are in [`.github/workflows/`](../.github/workflows/):

- `check.yml`: the same steps as `make check`, with PostgreSQL and Redis as services, plus the production build of the
  web app. Another job builds the images, runs the site from them with the settings of production and asks each part
  for something.
- `conventions.yml`: the PR title and every commit message follow Conventional Commits.

Actions are pinned by commit SHA. Dependabot proposes their updates every week, and the ones of the images.

## Claude Code

Claude Code reads [`AGENTS.md`](../AGENTS.md) through `CLAUDE.md`, plus the path-scoped rules in
[`.claude/rules/`](../.claude/rules/). `.claude/settings.json` sets permissions and these hooks:

| Hook | Event | What it does |
| --- | --- | --- |
| `session_context.py` | Session start | Prints the branch and its issue, uncommitted changes, the state of PostgreSQL and Redis, and setup warnings |
| `guard_bash.py` | Before Bash | Denies shadow-library URLs, `--no-verify`, force pushes to `main`/`dev`, tag rewrites, squash merges, npm/yarn, and Poetry under a foreign virtualenv |
| `lint_on_edit.py` | After Edit/Write | Runs the pre-commit hooks that apply to the edited file |
| `stop_check.py` | End of turn | Fails if models changed without a migration, or the web app has type errors |
| `notify.py` | Notification | Desktop notification through `notify-send` |

Agents in [`.claude/agents/`](../.claude/agents/):

- `legal-reviewer`: read-only review of sources, rights, downloads and personal data against the legal rules. Run it
  before a PR that touches ingest, rights, downloads or accounts.
- `docs-reviewer`: checks the docs against the code and fixes Markdown only. Run it before every milestone tag.

The hooks are standard-library Python and pass Ruff and mypy in strict mode like the rest of the code. Personal
overrides go in `.claude/settings.local.json`, which is git-ignored.
