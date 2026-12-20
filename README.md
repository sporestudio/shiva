# La planta de Shiva

*Be free to read.*

Find any book and download the free ones. La planta de Shiva searches several legal catalogs at once (Project
Gutenberg, Internet Archive, Open Library...) and shows one record per work. Free books (public domain or openly
licensed in your country) can be downloaded in the format you like, without an account. Books still in copyright
point you to your public library, to bookshops, or to an alert for when they become free.

Only legal sources are used. Availability is computed per country, and anything that cannot be verified is not
offered for download.

## Stack

Django 6.1 with Django Ninja and django-allauth, PostgreSQL 18, Celery with Redis, and a Next.js 16 web app in
TypeScript. See [design decisions](docs/design-decisions.md).

## Getting started

```sh
make setup      # dependencies, .env, Git hooks
make dev        # everything: http://localhost:3001, and the API at http://localhost:8000/api/docs
make ingest     # in another terminal, the first time: the catalog of Project Gutenberg and 100 books
```

More in [development](docs/development.md). Documentation index: [docs/](docs/README.md).

## Contributing

Reports, ideas and code are welcome: start with [CONTRIBUTING.md](CONTRIBUTING.md). Everybody who takes part follows the
[code of conduct](CODE_OF_CONDUCT.md). Report vulnerabilities in private, as the [security policy](SECURITY.md) says.

## Status

Early development: see the [roadmap](docs/roadmap.md).

## Licence

The code is under the [GNU Affero General Public License 3.0](LICENSE): you may use, change and share it, and whoever
runs a changed version as a website has to offer its source code to the people who use it. The books are not part of it:
each one has its own rights.
