# Roadmap

## Status

The site works from end to end with the real catalog of Project Gutenberg (`make ingest`): search, book pages with
downloads computed per country, accounts, the personal library and the reports of problems. There is no release until
everything works. The site runs in containers ([design decision 18](design-decisions.md#18-everything-runs-in-containers)).
The next steps are the storage of the books outside them ([issue 30](https://github.com/sporestudio/shiva/issues/30)) and
more sources.

## First version (`v0.1.0`)

Tracked in the [epic](https://github.com/sporestudio/shiva/issues/1), with one story per step. Steps from the brief (section 9), in order:

1. [x] Repository structure, `docker-compose.yml` (PostgreSQL, Redis).
2. [x] Data model (brief, section 5): Author, Work, Edition, Contributor, File, Source, RightsStatus,
   TakedownRequest, and migrations. LibraryEntry comes with the personal library (step 7).
3. [x] Project Gutenberg connector from the offline catalog, with a nightly task
   ([design decision 17](design-decisions.md#17-the-ingest-connectors-that-read-one-loader-that-writes)).
4. [x] Rights calculation per country, starting with Spain.
5. [x] Search endpoint with trigrams and filters ([design decision 12](design-decisions.md#12-search-with-trigrams-over-one-normalised-column)).
6. [x] Web: header and the Home, Results and Book screens, with the form to report a problem
   ([design decision 15](design-decisions.md#15-reports-without-an-account-limited-by-address)).
7. [x] Accounts and the personal library ([design decision 14](design-decisions.md#14-one-table-for-the-personal-library)).
   The alerts are kept; the emails are a [story of their own](https://github.com/sporestudio/shiva/issues/16).
8. [ ] Format conversion with Calibre (see [design decision 11](design-decisions.md#11-format-conversion-deferred-mobi-out-of-the-first-version-proposed)).

## Known gaps

- The IRC client ([design decision 19](design-decisions.md#19-irc-one-process-and-events-instead-of-the-library)) connects
  and tells what happens, but nothing uses it yet ([issue 29](https://github.com/sporestudio/shiva/issues/29)).
- Many free books stay `unknown` because nothing states their original language. Wikidata (CC0) is the candidate to fill
  it in; it needs its page in `docs/sources/` first.
- File storage (django-storages with R2) is planned, not built ([design decision 10](design-decisions.md#10-files-local-disk-in-development-s3-compatible-storage-in-production-planned)).
- `eslint-config-next` 16.5 declares peer dependencies on ESLint 9 for some plugins while the app uses ESLint 10. It
  works; recheck when Next.js updates it.

## Before launch

- The site has to link to its source code: the AGPL asks for it ([design decision 20](design-decisions.md#20-the-code-is-under-the-agpl-30)).
- The proxy in front has to remove the header `x-middleware-rewrite`, which tells the internal address of the API.
- The backend must only be reachable through the proxy that sets `COUNTRY_HEADER`: whoever reaches it directly can
  choose a country.
- The terms and the privacy policy do not exist yet. Joining already asks to accept them and stores when
  (`User.terms_accepted_at`), so nobody may join in production before they are published and linked from the form.
  The privacy policy must be linked from the form to report a problem too, and cover the address (IP) of the visitors,
  which the limits keep in the cache, the downloads that a library records, and the provider of email.
- Delete the accounts whose email address is never confirmed, after some days: they may hold the address of somebody who
  did not ask for one. Nothing does it yet.
- Choose the provider of email and set the `SMTP_*` variables and `DEFAULT_FROM_EMAIL`, with an address of a domain that
  allows that server (SPF, DKIM). It receives the addresses of the readers: sign its data processing agreement, check
  where and for how long it keeps the data, and turn off the tracking of links, which carry the keys of the accounts.
- Decide whether the site may use the public API of VirusTotal
  ([its conditions](development.md#checks-of-the-files)), and only then set `VIRUSTOTAL_API_KEY` and `HTTP_CONTACT`.
- Set `WEB_ORIGIN` to the public `https` address: the links of the emails start with it.
- Notice when an email cannot be sent, without writing the address in the logs. Today the reader only sees an error.
- Set `CACHE_URL` and `TRUSTED_PROXY_COUNT`. Without them, the limits on attempts to sign in and on reports are
  counted by each process, and for all visitors together.
- Somebody has to look at the reports in the admin site every day: nothing announces a new one yet.
- Run Django's `clearsessions` every day: expired sessions stay in the database until then.
- Questions for a lawyer, found in the review of the rights engine:
  - Do posthumous first publications or recent typeset editions carry extra rights in Spain? The rules only use years
    of death.
  - When is a licence typed by the person who uploaded a file (Internet Archive) enough to call an edition free?
  - Is it enough to infer the original language from the subjects of the Library of Congress, as the connector of Project
    Gutenberg does, until a source states it?
  - Should an author who died close to the limit need a margin? Project Gutenberg marks doubtful years on its website,
    but not in its catalog.
  - Can we serve the covers inside the files of Project Gutenberg, when the record does not name the artist?
  - How long are the reports of readers kept, with their optional email address?
- More questions for a lawyer, found in the review of the accounts and the reports:
  - Does the site need a legal notice with the identity of its owner and a contact address (LSSI, art. 10)? Today the
    only channel is the form of each book, with a limit of 20 reports an hour.
  - What must a person who claims rights receive (an acknowledgement, a decision with reasons, a deadline), and do the
    notice rules of the Digital Services Act (art. 16) apply?
  - Is one box right for accepting the terms and the privacy policy, and does joining need a minimum age (14 in Spain)?

## Open questions (from the brief, section 8)

- Keep the Spanish name or switch to "Shiva's Plant".
- Launch countries and their copyright terms.
- Providers for "Find a library" and "Find a bookshop" (affiliate links as possible income). Until they are chosen,
  `web/src/lib/providers.ts` links to the WorldCat search and to Todos tus libros (Spain only), without affiliation.
- Funding model: advertising conflicts with Project Gutenberg's terms.
- Storage and traffic cost of our own copies of free books.
- Where the synopses come from: a publisher's text has rights of its own. Connectors leave the field empty until this is
  decided.
- Legal review before launch.
