# Project Gutenberg

Checked on 2026-12-19 against its [robot policy](https://www.gutenberg.org/policy/robot_access.html),
[mirroring page](https://www.gutenberg.org/help/mirroring.html),
[offline catalogs](https://www.gutenberg.org/ebooks/offline_catalogs.html),
[terms of use](https://www.gutenberg.org/policy/terms_of_use.html) and
[licence](https://www.gutenberg.org/policy/license.html). Check them again before launch.

## What we use

| What | From where | How often |
| --- | --- | --- |
| Catalog | `feeds/rdf-files.tar.bz2`, in the `gutenberg-epub` module of `gutenberg.pglaf.org`, by rsync | Every night |
| Books | `<number>/pg<number>.epub`, in the same module, by rsync | Once per book, the most read first. One that does not pass the checks, again after a month |

Never the website: it "is intended for human users only" and blocks robots. The mirroring page names this rsync server,
and asks to use rsync and not wget or cURL. rsync sends no User-Agent, so there is no contact to declare. It publishes no
rate limit: we open one connection at a time, one for the catalog and one for every 50 books, 400 books a night.

## Terms

- **Catalog:** "The catalog data are granted to the public domain."
- **Copies:** "Project Gutenberg welcomes sites to mirror (copy) our collection."
- **Notice:** section 1.E.1 of the licence asks to show a set text, with a link to the licence, next to every copy. The
  book page does (`Source.notice`).
- **Files:** only verbatim copies keep the name. We serve them as they come, with the licence that each one has inside.
- **Money:** charging for the copies costs royalties and the trademark. Downloads are free, and ads are out (see the
  open questions of the [roadmap](../roadmap.md)).
- **Links:** to the page of the book, never to a file on its servers.
- **Copyright:** its books are free in the United States. Outside, it asks everybody to check the local law.

## What we take from a record

- **Only what is in the public domain in the USA.** The 861 records marked "Copyrighted" are published with a permission
  that does not cover us. Sounds, images and data sets are left out too.
- **The rights are ours to compute**, from the years of death of the authors and of everybody else in the record. An
  unknown role counts as a person with rights.
- **The original language is inferred.** Gutenberg does not record it, and without it an edition is taken for a
  translation. It is only set when the subjects make the book a piece of a literature ("Spanish poetry"), or its only
  literary class is English or American (PR, PS) and its subjects say fiction, poetry or drama; the text is in that
  language; and nothing in the whole record speaks of a translation. Books about literature and modernised texts are
  left out. The rest stays `unknown` until an admin fills it in.
- **A sign of a translation** ("from the Russian of...", or a modernised old text) without a translator keeps the edition `unknown`, even if
  another edition settles the original language of the work.
- **The EPUB without images.** The illustrators are not always in the record: the most read edition of *Pride and
  Prejudice* has 24 MB of drawings by somebody it does not name.
- **Only what passes the checks** ([development](../development.md#checks-of-the-files)): the file has to say the number and
  the language of the record, and have nothing that runs.
- **No synopsis.** The summaries of the catalog are generated automatically and nothing states their licence.

## Known limits

- The EPUB without images keeps the cover, whose artist may not be in the record. This is a question for the lawyer.
- The years of death are the ones of the catalog. It marks doubtful years on its website, but not in this file.
- A record may leave out a translator, or who wrote an introduction or the notes, and say nothing that gives it away.
  When its texts do ("with an introduction by...") and no role names anybody, somebody unnamed keeps it `unknown`.
- An author of the English class may have written in another language. Only the subjects would tell.
- If an admin corrects the year of an author and Gutenberg has the same person under two identifiers, the books of the
  other one keep its year.
- A file that Gutenberg replaces after we copied it, perhaps because of its rights, is not copied again.
- The same text published again with another title or volume is a new work, even if the first one was taken down.
  With the same title, author and language, it is hidden like the first one until an admin shows it.
- A book that leaves the catalog is hidden on the next run, like a takedown, and only an admin can show it again. If
  more than one in a hundred of the visible ones are missing, the catalog is taken for a broken one and nothing is hidden.
