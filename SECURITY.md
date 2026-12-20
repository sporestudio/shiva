# Security policy

## Supported versions

There is no release yet. Only the last commit of `dev` gets security fixes.

## Report a vulnerability

**Do not open an issue or a pull request:** anybody can read them. Write in private to the maintainer,
[@sporestudio](https://github.com/sporestudio): the website linked from that profile has an email address.

Please include:

- what an attacker can do, and what they need for it (an account, a certain setting)
- the steps to repeat it, or a small program that shows it
- the commit you tested, and whether the site ran with `make dev` or with `make site`
- how you want to be named when it is fixed, if you want to be

One person maintains the project, so an answer may take some days. You will be told whether the problem is confirmed and
when it is fixed. Please keep it private until then. There are no rewards.

## What to look for

There is no public site yet: test your own copy, never the site or the data of somebody else. These problems matter the
most:

- downloading a book that the site does not offer as free in the country of the visitor, or one that was taken down
- reading or changing the account, the library or the reports of another person
- entering the admin site, or signing in without the password
- running code or reading files on the server, for example with a file or a catalog that the ingest reads
- getting the address, the email or the searches of the readers

## What is not a vulnerability

- The values of `.env.example` and the ports of `docker-compose.yml`, which are only for development.
- What the [roadmap](docs/roadmap.md#before-launch) already lists as work to do before launch.
- A dependency with a known problem that does not affect this project. If it does, say how.
- The report of an automatic tool, without a way to use what it found.

A book with wrong data, a broken file or a claim about its rights goes in the form on the page of that book.
