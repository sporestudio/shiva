# Contributing to La planta de Shiva

Thank you for your interest in the project. You can help by reporting a problem, suggesting an idea, improving the
documentation or writing code. Everybody who takes part follows the [code of conduct](CODE_OF_CONDUCT.md).

The project is in early development: the [roadmap](docs/roadmap.md) says what works and what comes next.

## Report a bug

Look first in the [open issues](https://github.com/sporestudio/shiva/issues). If nobody has reported it, open a new one
with:

- what you did, step by step
- what you expected, and what happened instead
- the browser or the operating system, and the messages of the logs if there are any

**Security problems:** do not open an issue, because anybody can read it. Follow the [security policy](SECURITY.md).

**A problem with a book** (wrong data, a broken file, a claim about its rights): use the form on the page of that book,
not an issue.

## Suggest an idea

Open an issue that says who needs it and why, before how to build it. The [design decisions](docs/design-decisions.md)
explain why things are the way they are, and may already answer it.

## Before you write code

Open an issue, or comment on an existing one, and wait for an answer before you start. It avoids two people doing the
same work, and work that does not fit the project. Small fixes, such as a typo, can go straight to a pull request.

The code is under the [AGPL 3.0](LICENSE). By sending a contribution, you agree to publish it under the same licence,
and you say that it is yours to give. You keep your rights over it.

## Set up the project

[Development](docs/development.md) lists the tools you need and every command. In short, from your fork:

```sh
make setup      # dependencies, .env and the Git hooks
make dev        # the whole site, at http://localhost:3001
make seed       # in another terminal: a small sample catalog, with made-up files
```

## Make a change

1. Create a branch from `dev`, named `<type>/<issue>-<slug>`: for example, `fix/38-readable-titles`.
2. Follow the code around yours. The conventions are in [`AGENTS.md`](AGENTS.md), and the detail of each language in
   [`.claude/rules/`](.claude/rules/).
3. Add tests for what is new. To fix a bug, write first the test that fails.
4. Update the documentation in the same branch. `AGENTS.md` has a [table](AGENTS.md#documentation) of what goes where.
5. Run `make check`. It runs the linters, the types and the tests, and it needs PostgreSQL and Redis (`make services`).

Everything in the repository is in English: code, comments, texts of the site, documentation and commits.

### New sources of books

A new catalog starts with its page in [`docs/sources/`](docs/sources/README.md): how it is read, its limits and its
terms of use. The [ground rules](AGENTS.md#legal-ground-rules) say which catalogs the project accepts. Discuss it in an
issue before you write the connector.

### Commits

Messages follow [Conventional Commits](https://www.conventionalcommits.org/), with the types `feat`, `fix`, `chore`,
`docs`, `refactor`, `test` and `ci`. The description starts with a capital letter, uses the imperative and takes fewer
than 72 characters:

```text
fix: Hide withdrawn books before anything else that can fail
```

A Git hook checks the format and runs the linters. Do not skip it with `--no-verify`: CI repeats the same checks.

## Open a pull request

- Open it against `dev`, with one topic. Small pull requests are reviewed sooner.
- Give it a title in the format of the commits.
- Say what changes and why, how you checked it, and which issue it closes (`Closes #12`). Add a screenshot if the site
  looks different.
- CI has to pass before the review.

The maintainer reviews and merges, with a merge commit and never a squash, so keep your commits tidy.

### Code written with AI

You can use AI tools. [`AGENTS.md`](AGENTS.md) has the instructions for them. You answer for what you send: read it,
understand it and test it before you open the pull request.
