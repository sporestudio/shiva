# La planta de Shiva: project brief

Summary of everything decided in the idea and design phase, written to start development on 18 December 2026.
Technical choices made since then are in [design decisions](design-decisions.md); this brief records the product.

## 1. What it is

**La planta de Shiva** is a website (and later a mobile app) to find books and download for free the ones that are
legally free.

- **Slogan:** *Be free to read*
- **Language of the site:** English. The brand name stays in Spanish.
- **How it works:** the user types a title or an author and picks a format. The site searches several legal catalogs
  at once and shows a single record per book.
- **Three paths per book:**
  1. **Free** (public domain or open licence): downloaded for free, in the chosen format, without an account.
  2. **In copyright:** no download. The site offers to borrow it from a public library.
  3. **Buy or wait:** links to bookshops, or an email alert when the book becomes free.
- **User account (optional):** a personal library (downloaded, to read and alerts) and preferences.
- **First version:** download only. No built-in reader.

## 2. Decisions

| Topic | Decision |
| --- | --- |
| Sources | **Legal catalogs only.** No Anna's Archive, Z-Library, LibGen or similar sites, not even as an intermediary. |
| Search scope | Any book can be searched. Only free books are downloaded; the others offer borrowing, buying or an alert. |
| Platform | Web first; mobile later. |
| Backend | Python. |
| Visual style | Classic, like an old reading club, in a **dark, achromatic** palette (greys only). |
| Language | English. |
| Logo | A horned mask drawn by the project's author. Two versions exist as transparent PNGs. |
| Icons | **No leaves or plants.** The logo is the only emblem. |

## 3. Legal framework and constraints

> This is general information, not legal advice. Consult a lawyer specialised in intellectual property before launch.

- **Spain, Criminal Code, art. 270.2:** punishes actively facilitating access to, or the location of, protected works
  without authorization, for direct or indirect profit and to the detriment of a third party. "Ordered and classified
  lists of links" are its explicit example. Penalties: 6 months to 4 years in prison and a fine. This is why the site
  only links to or serves free content.
- **Administrative blocking:** in April 2026 the Spanish Ministry of Culture blocked Anna's Archive through the
  Intellectual Property Commission. Anna's Archive announced its closure on 16 December 2026, after losing its servers.
  In 2026 it accumulated US judgments of about 341.7 million dollars.
- **Public domain depends on the country:**
  - In Spain: authors who died before 7 December 1987, 80 years after their death. In 2026, authors who died up to
    1945 are free, and on 1 January 2027 those who died in 1946 join them. Authors who died after that date: 70 years.
  - **Translations and illustrations have rights of their own.** A classic can be free while its modern translation
    is not.
  - The site is in English and will have an international audience, so **a book can be free in one country and not in
    another.** Availability must be computed per country, and anything that cannot be verified is treated as **not
    downloadable**.
  - Project Gutenberg does not guarantee that its books are free outside the US. The `copyright` field of Gutendex
    refers to the US.
- **Takedown channel:** the site needs a "Report a problem" or takedown request form, with a fast response.
- **GDPR:** since there are accounts and history, ask for the minimum data, publish the privacy policy and allow
  **deleting the account and its data** (already in the design).
- **App stores:** Apple asks for proof of authorization to download third-party content (guideline 5.2.3). The licence
  of each source must be documented.

## 4. Data sources

**Architecture principle:** our own index. A nightly process downloads the catalogs, merges the editions of each work
and stores format, language, source and rights. Searches run against that index, never against the sources' websites
in real time.

| Source | Access | Important terms | Phase |
| --- | --- | --- | --- |
| Project Gutenberg | Downloadable catalog (nightly XML/RDF) or Gutendex (JSON API in Django, MIT licence; recommends running your own instance) | Its website is for humans only: robots are blocked. Don't link directly to the files, but to the book page, or serve our own copy from a mirror. It does not tolerate ad-supported pages that leave it the cost of serving the files. Apps that use its OPDS must identify themselves with a User-Agent that includes a contact. It plans to retire the XML OPDS in 2027. | 1 |
| Internet Archive | Search API (`advancedsearch.php`) and metadata API (`/metadata/{id}`) | Mixes free and protected works: the rights of each one must be filtered. | 1 |
| Open Library | Search API (`search.json`), covers and records. Monthly data dumps. | 1 request/s, or 3/s with a User-Agent that includes the app name and a contact. No HTML scraping, no spreading requests across IPs. **Not suitable as the backend of a high-traffic commercial service.** For bulk data, use the dumps. The `ebook_access` field is `public`, `borrowable`, `printdisabled` or `no_ebook`. | 1 (records and covers) |
| DOAB (academic books) | REST API, OAI-PMH, dumps | CC0 metadata. The licence of each book varies. | 2 |
| Standard Ebooks | OPDS | Full access for patrons, sponsors or contributors. English only. | 2 |
| Others (Wikisource, national libraries...) | To study | Ask for permission or an agreement if they have no API. | 2 |

## 5. Architecture and recommended technologies

| Part | Technology | Reason |
| --- | --- | --- |
| Backend | Python, **Django** + **Django Ninja** (API) | Users, permissions and admin site included. Gutendex also uses Django. |
| Database and search | **PostgreSQL** with full-text search and `pg_trgm` for typo tolerance | One system at the start; Meilisearch if it falls short. |
| Background tasks | **Celery + Redis** | Update catalogs, compute rights and convert formats. |
| Files | S3-compatible storage | Our own copies of free books and covers. |
| Format conversion | **Calibre** (`ebook-convert`) in a separate service | Generate AZW3, MOBI or PDF from EPUB. |
| Web | **Next.js** (React) + **TypeScript** | Book pages indexable by search engines. |
| Mobile | Installable web app (**PWA**) first; then **Capacitor** | Reuses the web. React Native is the alternative for a more native feel. |

Backend alternative: FastAPI, lighter, but registration and the admin site would have to be built separately.

### Suggested repository layout

```text
la-planta-de-shiva/
├── backend/          # Django + Django Ninja
│   ├── catalog/      # works, editions, files, sources, rights
│   ├── ingest/       # one connector per source + Celery tasks
│   ├── accounts/     # users and preferences
│   └── library/      # personal library and alerts
├── web/              # Next.js + TypeScript
├── converter/        # Calibre service
├── docs/             # this file, decisions, licence of each source
└── docker-compose.yml
```

### Initial data model (proposal)

- **Author**: name, birth year, **death year** (key for rights).
- **Work**: title, sort title, authors, original language, year of first publication, subjects.
- **Edition**: work, language, publisher, year, **contributors with their role** (translator, illustrator) and death
  year, source and identifier in the source.
- **File**: edition, format (EPUB, PDF, MOBI, AZW3), storage location, size, checksum, whether it is a conversion and
  from which file.
- **Source**: name, terms of use, access method, date of the last sync.
- **RightsStatus**: edition, **country**, status (`free` / `copyrighted` / `unknown`), reason and calculation date.
  Only `free` can be downloaded.
- **User**, with preferences: preferred format, book language and email alerts.
- **LibraryEntry**: user, work or edition, status (`downloaded` / `to_read` / `alert`), format and date.
- **TakedownRequest**: takedown requests and their handling.

### Search flow

1. The user searches by title or author, with filters for availability, format and language.
2. Our index is queried and editions are grouped by work.
3. Availability is computed for the visitor's country.
4. Free: record with formats and download from our own copy. In copyright: record with borrowing, buying and alert.

## 6. Features

### First version

- Search by title or author, with filters for availability, format and language.
- A single record per work, with editions, source, licence and an explanation of why it is free.
- Download without registration.
- Registration with email, login, password recovery and account deletion.
- Library with three tabs: Downloaded, To read and Alerts.
- Useful empty states, with legal alternatives.
- "Report a problem" or takedown form.

### Later

- Built-in reader (foliate-js or epub.js) with synced progress.
- Collections, notes and ratings.
- Send to Kindle or other readers.
- Recommendations and alerts for newly free works.
- Mobile app.

A limitation that shapes the design: a website cannot see the files downloaded to the device. The library keeps a
record of each book and lets the user download it again.

## 7. Design

The prototypes are on the design canvas, page "La planta de Shiva":
[design canvas](https://claude.ai/artifact/VAUqNrS18jiwZLE5p93rhb). They can be exported from the canvas under
Share › Export (PNG, PDF or HTML) as a visual reference. A second page of the canvas keeps the discarded designs.

### Colour tokens (all achromatic)

| Token | Value | Use |
| --- | --- | --- |
| `--wall` | `#161616` | Header and dark bands. Background: `repeating-linear-gradient(90deg, #161616 0 38px, #1A1A1A 38px 40px)` |
| `--wall-stripe` | `#1A1A1A` | Stripes of the dark background |
| `--paper` | `#DCDCDC` | Main background. Also the text colour on dark backgrounds. |
| `--paper-2` | `#CFCFCF` | Secondary background |
| `--card` | `#E8E8E8` | Cards (formats, options, empty states) |
| `--ink` | `#151515` | Main text |
| `--muted` | `#474747` | Secondary text |
| `--primary` | `#1C1C1C` | Primary buttons, links, logo seal. Button text in `--paper`. |
| `--light-accent` | `#C4C4C4` | Slogan in the header, header search button, light logo, double rules |
| `--border-strong` | `#6E6E6E` | Secondary button borders, corner ornaments, focus outline |
| `--line` | `#8F8F8F` | Separators, inner frame of cards, dotted lines |
| `--text-on-dark` | `#C8C8C8` | Secondary text on dark backgrounds |
| `--placeholder` | `#5C5C5C` | Placeholder text in fields, in italics |
| `--selected` | `#CCCCCC` | Selected format |
| `--notice` | `#C9C9C9` | Confirmation message |
| Covers | `#3A3A3A`, `#2E2E2E`, `#262626`, `#454545`, `#333333`, `#404040`, `#4A4A4A` | Backgrounds of generated covers; text `#E6E6E6` |
| Shelf | `#262626` | Bar under the books in "My library" |

### Typography (Google Fonts)

- **Headings:** *IM Fell Double Pica*, weight 400, line height about 1.04. Home H1: `clamp(46px, 6.6vw, 82px)`; H1 on
  other screens: `clamp(42px, 5.4vw, 66px)`; brand name: 30px.
- **Body:** *Libre Caslon Text* (400, 700 and italic), 17px, line height 1.55. Form labels and author bylines are in
  italics.

### Components and patterns

- **Header:** light logo (56px high) + "La planta de Shiva" + slogan "Be free to read" in 14px italics (not on the home
  page, where the slogan is the headline). Navigation: Search, My library and Join (or My account when signed in). The
  current page is underlined in `--light-accent`. On "Results", the Search link is replaced by a search field.
- **Ballot card:** `--paper` background, shadow, 1px inner frame 12px from the edge and corner ornaments.
- **Fields:** no box, only a 2px dotted bottom line.
- **Buttons:** no rounded corners. Primary: `--primary` with `--paper` text. Secondary: transparent with a 1px border.
- **Filters and tabs:** toggle buttons with `aria-pressed`.
- **Generated covers:** no image. Grey background with a dark spine on the left, 1px inner frame, title in IM Fell and
  author in italics. They can later be replaced by covers from the Open Library API.
- **Bookshelf illustration:** SVG of four shelves with grey spines, behind the search box on the home page and on the
  signup page.
- **Seal:** 132px circle in `--primary` with the light logo, over the corner of the ballot card. Hidden below 980px.
- **Accessibility:** touch targets of at least 44px; 3px focus outline in `--border-strong` with a 3px offset; every
  field with its `label`; `aria-live` on counts and confirmations; `aria-current` in the navigation.
- **Responsive layout:** 1200px max container with 40px side margins. Grids fold to one column on mobile and the
  navigation moves to a second line.

### Screens and copy

#### 1. Home (`/`)

- Ballot card: "Request slip" · H1 **Be free to read** · "Take a seat and ask for a book. We search the legal
  libraries for you, and every free book is yours to keep."
- Form: "Title or author", "Format" (Any, EPUB, PDF, MOBI, AZW3) and a "Find the book" button.
- "For our next meeting": a list of classics (title, author in italics, dotted line and "Download free").
- Dark band "Three ways to read", with three columns headed by a double rule:
  - *Free books are yours*: Download public domain and openly licensed works in the format you like. No account
    needed.
  - *Newer books are lent*: If a book is still in copyright, we show you how to borrow it from your public library.
  - *The rest can be bought*: We point you to bookshops, or let you know when the book becomes free.

#### 2. Results (`/search?q=`)

- Filters: Availability (All / Free only / In copyright), Format (EPUB, PDF, MOBI, AZW3; one at a time, a second click
  clears it), Language and "Clear filters".
- "Results for “Austen”" and a count such as "7 books, 6 free to download".
- Row: cover thumbnail, title, "Author, year. Language", a note ("Public domain. EPUB, PDF..." or "In copyright:
  borrow, buy or get an alert") and a "Download free" or "See options" button.
- No results: logo, "We could not find that book", "Check the title, try the author alone or clear a filter. Your
  public library may also have it."

#### 3. Free book (`/book/:id`)

- "Back to results", large cover, title, byline ("Jane Austen, 1813. In English") and synopsis.
- "Choose a format" card: EPUB (Phone and tablet), PDF (Computer and print), MOBI (Older Kindle), AZW3 (Kindle).
- Buttons "Download EPUB free" (changes with the format) and "Save for later" / "Saved". Below, the origin of the file
  in italics.
- On download: "Your download has started and the book is in your library. See my library".
- "Why it is free" (explains the rule applied) and "Where it comes from", with the "Report a problem" link.

#### 4. Book in copyright (`/book/:id`)

- "This book is still in copyright, so we cannot offer a download. Here is how you can get it."
- *Borrow it*: Free with your public library card. → "Find a library"
- *Buy it*: In print or as an ebook. → "Find a bookshop"
- *Wait for an alert*: We email you if a free, legal edition appears. → "Alert me" / "Remove alert" ("Alert saved in
  your library.")
- "Meanwhile, free books by [author]", with three free titles by the same author.

#### 5. My library (`/library`)

- "Your files are on your device. We keep the list here so you can download them again at any time."
- Tabs with counts: Downloaded / To read / Alerts, and a "Search my library" field.
- Covers on a shelf, with title, information ("EPUB, 17 December", "Free in EPUB", "In copyright"), action (Download
  again / Download free / See options) and "Remove".
- Empty: "This shelf is empty", "Find a title to download, or save it for later." → "Find books"

#### 6. Account (`/account`)

- Signed out: "Your library card", "You can download without an account. With one, you can also:" and three benefits
  (Download your books again on any device · Save titles for later · Get an alert when a book becomes free).
- Join / Sign in switch, "Email", "Password" (help: "At least 10 characters." or "Forgotten it? We can email you a link
  to change it."), "I accept the terms and the privacy policy" (Join only) and a Join / Sign in button.
- Signed in, "My account": Preferred format, Book language, Email alerts ("Only when a book you follow becomes
  free."), Go to my library, Sign out and Delete account and data.

## 8. Open items and questions

- Confirm that the name stays in Spanish or switch to "Shiva's Plant".
- **Launch countries** and the table of copyright terms for each.
- Provider for "Find a library" and "Find a bookshop" (affiliates as possible income). eBiblio only works for Spain.
- Funding model. Advertising conflicts with Project Gutenberg's terms.
- Storage and traffic cost of our own copies of the books.
- Legal review before launch.
- Competition in English: Project Gutenberg, Standard Ebooks and ManyBooks. The difference is searching several
  catalogs at once, the personal library and the design.

## 9. Proposed first steps

1. Create the repository with the layout above and `docker-compose` (PostgreSQL, Redis).
2. Backend: Django project, the models of section 5 and migrations.
3. Project Gutenberg connector from the downloadable catalog (not its website), with an ingest task.
4. Rights calculation per country, starting with Spain.
5. Search endpoint with PostgreSQL and filters.
6. Next.js web app: colour tokens and typography, header and the Home, Results and Book screens.
7. Accounts and the personal library.
8. Format conversion with Calibre.

## 10. References

- [Feasibility report](https://claude.ai/artifact/JDNorDkG3KxAU1LUpPgJkQ) (written in Spanish, when the project was
  going to be in Spanish)
- [Design prototypes](https://claude.ai/artifact/VAUqNrS18jiwZLE5p93rhb)
- [Spanish Criminal Code, art. 270](https://www.iberley.es/legislacion/articulo-270-codigo-penal)
- [Project Gutenberg terms of use](https://gutenberg.org/policy/terms_of_use)
- [Project Gutenberg offline catalogs](https://www.gutenberg.org/ebooks/offline_catalogs)
- [Gutendex](https://github.com/garethbjohnson/gutendex)
- [Open Library API](https://openlibrary.org/developers/api)
- [Internet Archive developers](https://archive.org/developers/)
- [DOAB metadata](https://www.doabooks.org/en/article/metadata)
- [Standard Ebooks feeds](https://standardebooks.org/feeds)
- [Public domain authors (BNE)](https://bne.es/en/services/public-domain-authors)
- [Closure of Anna's Archive](https://elfolio.es/cierre-de-annas-archive/)
- [Apple App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)
