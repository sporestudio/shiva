---
paths:
  - "backend/ingest/**"
  - "backend/catalog/**"
  - "backend/tests/ingest/**"
  - "backend/tests/catalog/**"
  - "docs/sources/**"
---

# Sources and rights rules

These rules carry the legal constraints of the project (brief, section 3). Getting them wrong exposes the author to
criminal liability (Spanish Criminal Code, art. 270.2). When in doubt, choose the option that offers **less**, and ask.

## Sources

- **Legal catalogs only.** Allowed sources are the ones listed in [`docs/sources/`](../../docs/sources/README.md),
  each with its terms of use. Never add, scrape, proxy, link to, or test against shadow libraries (Anna's Archive,
  Z-Library, LibGen, Sci-Hub and similar), not even as an intermediary. The Bash guard denies network calls to them.
- A new source needs a page in `docs/sources/` first: access method, rate limits, required User-Agent, license of the
  metadata and of the files, and what may be linked or mirrored. No connector without that page.
- **Build our own index.** Ingest runs as a nightly Celery task from each source's bulk catalog or dump. Searches hit
  our PostgreSQL index, never the sources in real time.
- One connector per source in `backend/ingest/<source>.py`. A connector returns the types of `ingest/records.py`; only
  `ingest/loader.py` writes them, and only `catalog/rights.py` decides rights. The loader applies what the source
  changed, never what an admin corrected, and hides what the source withdraws.
- What an admin changes in an author, a work or an edition is kept in `corrected_fields`, and no source writes it again.
  A contributor with another year than the source's is kept too.
- Books are hidden, never deleted: the ingest would bring a deleted one back.

## Source-specific terms

- **Project Gutenberg:** use the offline catalog (RDF) and the files of its mirror, by rsync, never its website
  (robots are blocked). Don't hotlink its files: link to the book page or serve our own copy from a mirror. No
  ad-supported pages that make Gutenberg pay for bandwidth. The `copyright` field means US status only.
- **Open Library:** at most 1 request/s, or 3/s with a User-Agent that names the app and a contact. No HTML scraping,
  no spreading requests across IPs. It is not a backend for a high-traffic service: use the monthly dumps for bulk
  data. `ebook_access` is `public`, `borrowable`, `printdisabled` or `no_ebook`.
- **Internet Archive:** mixes free and protected works; every item needs its own rights check.
- Every HTTP client identifies itself with a User-Agent that names the app and a contact address read from the
  settings, never a hard-coded personal address.

## Rights

- Rights are computed **per edition and per country** and stored as `RightsStatus` (`free` / `copyrighted` /
  `unknown`), with the reason and the date of the calculation.
- **Only `free` is downloadable.** `unknown` is treated exactly like `copyrighted`. Never fall back to "probably
  free".
- The rules live in one pure module (`catalog/rights.py` or a `catalog/rights/` package): no I/O, no ORM queries, no
  `today()` calls inside. The date and the country are inputs, so results are reproducible and testable.
- Contributors have rights of their own. An edition is free only when the author **and** every translator and
  illustrator of that edition are free in that country. A missing death year makes the result `unknown`, with one
  exception that opens no download: a contribution published less than the shortest term ago is `copyrighted`, because
  its author is taken to be alive when it was published.
- An edition in another language than the original, or of a work whose original language is not recorded, is a
  translation: without a recorded translator it is `unknown`. Record introductions and notes as a contributor too.
- When a source does not record the original language, a connector may infer it only from its subjects, as described in
  the page of the source, and never when anything speaks of a translation. `Edition.may_be_translated` then asks for a
  translator, whatever the work says.
- Only the year of death is stored, so a year split by a change of law gets the longer term (Spain, 1987).
- An open licence stated by the source (CC0, CC BY, CC BY-SA) makes the edition `free`. Licences with NC or ND
  conditions are not in the list: adding one needs a decision.
- After changing a work, an author, an edition or a contributor, call `catalog.services.refresh_work`: it recomputes
  the rights and the search text. The admin site already does.
- Country terms (start with Spain):
  - authors who died before 7 December 1987: 80 years after death, counted from 1 January of the following year;
  - authors who died on or after that date: 70 years, counted the same way;
  - Spain is the first table; each new country is a table with its own tests.
- Every status carries a human-readable reason; it feeds the "Why it is free" section of the book page.
- Test the rules table-driven, including the edges: the 1 January rollover, a translator still in copyright, a
  missing death year, a country without a table.

## Takedowns

- A takedown request must be able to hide a work, an edition or a file immediately, for every country, without a
  deploy. Hidden items never reach search results or downloads.
- Anybody can report a problem from the page of a book, without an account. A report asks for nothing personal except an
  optional email address, and is never tied to the session of a reader.
- Hiding a file hides its conversions. A conversion points straight at its original, in the same edition: code that
  creates files calls `File.clean()`, which checks it.
- Queries for readers start from `visible_works`, `visible_editions` or `downloadable_files` (`catalog/search.py`).
