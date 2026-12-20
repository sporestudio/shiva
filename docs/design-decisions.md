# Design decisions

Technical choices with trade-offs, newest last. Each entry says what was decided, why, and what was given up. When a
decision changes, add a new entry that supersedes the old one instead of rewriting it.

The product decisions (legal sources only, English UI, achromatic style, download-only first version) are in the
[brief](brief.md), sections 1 and 2.

## 1. Django and Django Ninja for the backend

**Decision:** Django 6.1 with Django Ninja for the JSON API.

**Why:** Django brings users, permissions, the admin site (needed to manage sources and takedown requests) and a
mature ORM with PostgreSQL support (full-text search, trigrams). Ninja adds typed endpoints with Pydantic schemas and
an exact OpenAPI schema, which the web app turns into TypeScript types. Gutendex, the reference Gutenberg API, is also
Django.

**Given up:** FastAPI is lighter and async-first, but accounts, admin and migrations would have to be assembled from
separate libraries.

## 2. PostgreSQL as database and search engine

**Decision:** PostgreSQL 18 for data and search, with `pg_trgm` (typo tolerance) and `unaccent`.

**Why:** one system to run at the start. Books come in many languages, so full-text search uses the `simple`
configuration with `unaccent` and trigrams, not a language-specific stemmer such as `english`.

**Given up:** a dedicated engine (Meilisearch) gives better relevance and facets out of the box. It stays the next step
if PostgreSQL search falls short.

## 3. Celery and Redis for background work

**Decision:** Celery 5 with Redis as broker, Celery beat for the nightly ingest, separate queues for ingest and
conversions.

**Why:** mature, well known, with scheduling, retries and routing built in. Redis also serves as cache and rate-limit
store.

**Given up:** Procrastinate (a PostgreSQL-only queue) would remove Redis from the stack, at the cost of a smaller
ecosystem.

## 4. Accounts with django-allauth in headless mode and session cookies

**Decision:** django-allauth (headless, `HEADLESS_ONLY = True`) provides signup, login, email verification and password
reset as a JSON API under `/_allauth/`. The browser authenticates with Django's session cookie and CSRF token. Users
sign in with email; the custom `accounts.User` has no username and was created before the first migration.

**Why:** these flows are security-sensitive and allauth has them done and maintained. Session cookies (`HttpOnly`,
`Secure`, same site) are safer in a browser than tokens in JavaScript and need no refresh logic.

**Given up:** JWT. If the mobile app needs tokens, allauth headless also offers an `app` client with session tokens.

## 5. Next.js with TypeScript for the web, styled with CSS Modules

**Decision:** Next.js 16 (App Router), React 19, TypeScript in strict mode, pnpm. Styling with CSS Modules and the
design tokens as CSS custom properties in `globals.css`. Fonts through `next/font/google`, self-hosted at build time.

**Why:** book pages must render on the server to be indexed by search engines. The design is bespoke (ballot cards,
corner ornaments, dotted inputs), so utility classes would save little; CSS Modules add no dependency and keep the
tokens in plain CSS.

**Given up:** Tailwind CSS v4 (faster prototyping, tokens in `@theme`), and Django templates with HTMX (one language,
but a weaker base for the later mobile app).

**Known tension:** Capacitor packages static files, while server rendering needs a server. A Capacitor shell that only
loads the remote site risks App Store rejection (guideline 4.2). The PWA works with Next.js as is; the mobile plan
(static export of the app screens, or React Native) is decided when mobile starts.

## 6. A typed API contract generated from OpenAPI

**Decision:** Ninja publishes `/api/openapi.json`; `make api-types` exports it with `manage.py export_openapi_schema`
and generates `web/src/lib/api/schema.d.ts` with openapi-typescript. The web app calls the API through openapi-fetch.
Both generated files are committed.

**Why:** a changed endpoint breaks the web build at compile time instead of in production. Committing the files lets
the web app build without a running backend.

## 7. Poetry, Ruff and mypy for Python

**Decision:** Poetry manages `backend/` with the virtualenv in `backend/.venv`. Ruff with every rule enabled and mypy
in strict mode with the django-stubs plugin. pytest with at least 90 % coverage.

**Why:** Poetry is what the author already uses. mypy rather than Pyright because the django-stubs mypy plugin
understands the ORM (fields, managers, querysets) and settings; Pyright in strict mode reports Django's dynamic parts as
unknown types.

**Given up:** uv (faster, manages Python versions too); Pyright (faster, better editor integration).

## 8. Local tool hooks instead of pinned remote hooks

**Decision:** Ruff, mypy, Prettier and ESLint run as `local` pre-commit hooks from `backend/.venv` and
`web/node_modules`. Remote hooks are kept only for tools that are not project dependencies (pre-commit-hooks,
yamllint, markdownlint, conventional-pre-commit), pinned by commit SHA.

**Why:** `backend/pyproject.toml` and `web/package.json` are the only places where tool versions are set, so the
editor, the hooks, `make` and CI always run the same versions. Pinning by SHA protects against a moved tag.

## 9. Configuration from the environment

**Decision:** settings read environment variables through `config/env.py`. Development loads a git-ignored `.env`
(copied from `.env.example` by `make setup`); variables already set always win. Secrets have no default outside
`DEBUG`.

**Why:** the same code runs locally, in CI and in production; a missing secret stops the server instead of falling
back to a known value.

## 10. Files: local disk in development, S3-compatible storage in production (planned)

**Decision:** not built yet. The plan is django-storages with Cloudflare R2 in production and the local filesystem in
development.

**Why:** serving book downloads is mostly egress traffic, which R2 does not charge for. MinIO, the usual local S3
stand-in, is no longer maintained as open source, so development uses the filesystem behind the same storage API.

## 11. Format conversion deferred; MOBI out of the first version (proposed)

**Decision:** proposed, pending the author's confirmation. Calibre's `ebook-convert` runs in a separate container when
conversions are needed. Project Gutenberg already provides EPUB and Kindle files, so the first version can serve the
source formats. MOBI is dropped from the first version: Amazon no longer accepts it and Send to Kindle takes EPUB.

**Why:** Calibre is heavy (GPL, Qt dependencies) and conversion quality needs testing per source; deferring it keeps
the first version small.

## 12. Search with trigrams over one normalised column

**Decision:** each work keeps a `search_text` column with its titles, the titles of its editions and its authors, in
lowercase and without accents. A search asks for every word in it; only when nothing matches does it fall back to
trigram similarity (`pg_trgm`). The same title goes first, then the whole words, and then the most read works in their
sources (`Work.popularity`, refreshed by the ingest). This narrows decision 2: no PostgreSQL full-text search and no `unaccent` for now.

**Why:** readers search by title or author, which are short texts in many languages. Full-text search adds ranking and
stemming for long texts, and neither helps here. One column with one GIN index serves both steps, and the same Python
function normalises the index and the query, so they cannot drift apart.

**Given up:** searching inside synopses or subjects. The column must be refreshed after a change
(`catalog.services.refresh_work`). The typo fallback uses the index, so its tolerance is a setting of the connection to
PostgreSQL (`DATABASES` in the settings): a connection pooler in between has to let it through.

## 13. The visitor's country comes from the proxy

**Decision:** the proxy or CDN in front of the site writes the country in a header, named by `COUNTRY_HEADER`. The web
app forwards it to the API, which computes the availability. Without a valid header nothing can be downloaded;
`DEFAULT_COUNTRY` only applies when no header is configured, and is empty outside development.

**Why:** rights depend on the country, so the answer must fail towards offering less. A CDN already knows the country;
a GeoIP database of our own would need updates and a licence.

**Given up:** the API trusts the header, so it must only be reachable through a proxy that overwrites it. Visitors
behind a VPN get the country of the VPN.

## 14. One table for the personal library

**Decision:** the three shelves (downloaded, to read, alerts) are rows of one `LibraryEntry` table, at most one per
reader, book and shelf. A download by a signed-in reader adds the book to its shelf with the format, and takes it off
the other two. The entries point at the work, not at the edition or the file, and are not in the admin site.

**Why:** the shelves only differ in their name and in the format of a download, so one table keeps the page to one
query. The availability is computed when the page is read, so a takedown or a change of rights shows at once. What
somebody reads is personal: nobody but the reader has a reason to browse it, and it is deleted with the account.

**Given up:** the history of downloads. Only the last format and date of each book are kept.

## 15. Reports without an account, limited by address

**Decision:** "Report a problem" is a form open to everybody. It asks for a reason, an explanation and an optional
email address, and creates a `TakedownRequest` for the admin site, where one action accepts it and hides the book. The
session is ignored. Each address can send 20 reports an hour.

**Why:** a rights holder must reach us without giving us an account, and the less we ask, the less we have to protect.
An open form attracts spam: the limit contains it without a captcha, which would send data about visitors to a third
party and get in the way of screen readers.

**Given up:** hiding a book as soon as it is reported. It would be faster, but anybody could empty the catalog. The
address of the visitor stays in the cache for an hour to count the reports, and is never stored with them.

## 16. One typeface, Vollkorn

**Decision:** the whole site is set in Vollkorn, in place of the IM Fell Double Pica (headings) and Libre Caslon Text
(body) of the brief. The sizes, weights and line heights of the brief stay.

**Why:** the author chose it. It is a book face that works at both sizes, it has an italic, and it covers Greek and
Cyrillic, which the titles of a worldwide catalog need. One variable font replaces five files.

**Given up:** the worn look of an old print that IM Fell gave to the headings.

## 17. The ingest: connectors that read, one loader that writes

**Decision:** a connector only turns a source into `Record` objects and fetches files; `ingest.loader` is the only code
that writes them, and `catalog.rights` the only one that decides rights. The loader keeps what the source said the last
time (`Edition.source_record`, `AuthorIdentity`) and applies only what the source has changed since. What an admin
changes is noted in `corrected_fields`, and no source writes it again. A book missing from the catalog of its source is
hidden. Files are copied a few per night, the most read first, and only when the edition
is free in some country.

**Why:** another source, whatever its protocol, adds a connector and nothing else. Comparing with the previous record
makes a second run cheap, and keeps the corrections of the admin site: without it, a year of death corrected today would
free the book again tomorrow. A book is withdrawn, at times, because of its rights, so leaving it up is not an option.

**Given up:** the original language is inferred only when the subjects settle it, so many free books stay `unknown`
(*Don Quijote* among them). Wikidata could settle most of them. Editions are joined into one work only by the same title
and authors: a translation with its own title is a work apart. Files corrected later by the source are not copied again.
An admin form left open during the ingest saves its old values, as corrections.

## 18. Everything runs in containers

**Decision:** the site runs in containers, to be declared with Terraform and able to move to Kubernetes
([issue 30](https://github.com/sporestudio/shiva/issues/30)). Code must not depend on a single process or on a local disk:
configuration comes from the environment, files go through Django's storage API, temporary files are deleted, locks live
in PostgreSQL (`ingest.services.only_one`) and limits in Redis.

There are two images. The one of the backend runs every process (API, worker, scheduler, migrations, IRC) with a
different command. Both run without privileges on a read-only file system. The web app sends `/api` and `/_allauth` to
the backend from `web/src/proxy.ts`, and not from the rewrites of `next.config.ts`, which are fixed when it is built: the
same image serves in every environment.

**Why:** these habits cost little now and a rewrite later. One image means that the API and the worker never run different
code. `/health/live` does not ask the database: if it did, an outage of PostgreSQL would restart every copy of the API,
which fixes nothing. On `SIGTERM`, the API finishes its requests; a worker gives its tasks 20 seconds and puts back in
the queue the ones that do not finish, so every task must be safe to repeat.

**Given up:** development still runs on the host, where it reloads faster, so `make site` is what tells whether the images
work. WhiteNoise serves the styles of the admin site from the API, which is simpler than a web server of its own. The
scheduler forgets when it last ran: a task whose time passes while it is stopped waits for the next night. Next.js adds
the internal address of the API to its answers (`x-middleware-rewrite`): the proxy in front has to remove it. The books
still live in a folder shared with the host, until [decision 10](#10-files-local-disk-in-development-s3-compatible-storage-in-production-planned)
is built, so for now the site cannot spread over several machines.

## 19. IRC: one process, and events instead of the library

**Decision:** `irc_client` wraps the Python [`irc`](https://github.com/jaraco/irc) library. `manage.py run_irc` is a
process of its own that keeps every connection in one thread: it joins the channels, comes back on its own with longer
and longer waits, writes no faster than servers accept, and says goodbye on `SIGTERM`. The networks come from the
environment (`IRC_NETWORKS`). The rest of the backend never sees the library: it gets typed events (`Connected`,
`Disconnected`, `Joined`, `Left`, `Message`) in the functions listed in `IRC_HANDLERS`, and answers with `client.send`.

**Why:** a connection lasts for days, so it is neither a web request nor a Celery task. A lock in PostgreSQL keeps a
second copy from fighting for the nickname, which Kubernetes would otherwise start on every deploy. The library has
traps that are dealt with once, in `connection.py`: it logs passwords, mixes the sign-ins of networks that share a
reactor, fails with text that is not UTF-8, and lets a carriage return start another command.

**Given up:** there are no file transfers (DCC): requests between programs are ignored. Messages are not stored, and
the ones waiting when a connection drops are lost. Handlers share the thread, so long work has to go to Celery. A
network that does not answer holds the others for up to 10 seconds at each attempt. During a deploy, the new process
fails until the old one leaves, and the platform has to start it again.

## 20. The code is under the AGPL 3.0

**Decision:** the code is published under the GNU Affero General Public License, version 3 only (`AGPL-3.0-only`).
Contributions come under the same licence.

**Why:** this is a website, and most free licences ask for nothing when a program is only run on a server. With the AGPL,
whoever runs a changed version for the public has to offer its source code, so the improvements stay free. The licences
of the libraries in use allow it.

**Given up:** some companies do not use or contribute to AGPL code. The site has to offer its own source code too, with a
link that does not exist yet. Once there is code of other people, another licence needs their permission.

## 21. Files are opened in a container without network

**Decision:** the worker fetches the files into a quarantine and never opens them. The `inspector` container reads them
from a folder that it cannot write, and answers in another one. It has no network, no passwords and no books, inspects
each file in a process with limits of memory and time, and ends after each batch, so Docker starts it clean. The worker
treats its answer as untrusted too. Then it compares the metadata with the catalog, asks VirusTotal about the SHA-256, and
only then stores the file. A download is refused when the file is not the one that was checked.

**Why:** the danger of a file is in opening it, and the worker has the password of the database. Starting a new container
for each file would need the socket of Docker in the worker, which is as good as being root in the host: worse than what
it protects from. The rules are strict because the books of Project Gutenberg allow it: the 200 stored when this was
written pass them all. The number of the book is compared and not the title, which is different in 19 of them.

Only the sum goes to VirusTotal. Uploading the files would add nothing to the checks, and gives them to a third party.

**Given up:** a file that VirusTotal has never seen passes, which says nothing about it. One false alarm of one
antivirus is enough to refuse a book, and an admin who shows it again will see it hidden at its next check. Without an
answer from VirusTotal, no more books are stored that night, and up to 50 that were fetched have to be fetched again.
Its public API has [conditions](development.md#checks-of-the-files) that may ask for a paid key. PDF and MOBI files are
only checked on the surface, because no source brings them yet. In development, `make ingest` opens the files in a
process of the computer, with the limits but without the isolation. On Kubernetes, the inspector will be a container
next to the worker. The sum of a file is computed at each download, which takes a moment for a large one.

## 22. Security headers written in the web app

**Decision:** `web/next.config.ts` sends the security headers with every page, and Django keeps sending its own with the
API. The Content Security Policy only lets a page load what comes from the site, and no other site can frame it.

**Why:** in the code, they are the same in every environment and CI checks them, whatever proxy is in front. The site
loads nothing from outside, not even its typeface, so the policy can be strict from the first day.

**Given up:** the scripts inside a page are allowed (`'unsafe-inline'`), because Next.js writes some and a page prepared
when the app is built cannot carry a random number for each visit. So the policy stops a script that comes from outside,
but not one that somebody manages to write in the page: React escaping every text is what prevents that. Browsers
remember for a year that the site uses `https`: once it is public, it cannot go back to `http`.
