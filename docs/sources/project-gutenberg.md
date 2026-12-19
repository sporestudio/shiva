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
| Books | `<number>/pg<number>.epub`, in the same module, by rsync | Once per book, the most read first |

Never the website: it "is intended for human users only" and blocks robots. The mirroring page names this rsync server,
and asks to use rsync and not wget or cURL. rsync sends no User-Agent, so there is no contact to declare. Every run uses
one connection.

## Terms

- **Catalog:** "The catalog data are granted to the public domain."
- **Copies:** "Project Gutenberg welcomes sites to mirror (copy) our collection."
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
  translation. It is only set when the subjects place the book in a literature ("Spanish poetry") or its class is English
  or American literature (PR, PS), the text is in that language, and nothing mentions a translator or a translation.
  The rest stays `unknown` until an admin fills it in.
- **The EPUB without images.** The illustrators are not always in the record: the most read edition of *Pride and
  Prejudice* has 24 MB of drawings by somebody it does not name.
- **No synopsis.** The summaries of the catalog are generated automatically and nothing states their licence.

## Known limits

- The EPUB without images keeps the cover, whose artist may not be in the record. This is a question for the lawyer.
- The years of death are the ones of the catalog. It marks doubtful years on its website, but not in this file.
- A file corrected by Gutenberg after we copied it is not copied again.
- A book that leaves the catalog is hidden on the next run, and only an admin can show it again.
