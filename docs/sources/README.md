# Sources

Every catalog the project reads from has a page here **before** any connector is written: access method, rate limits,
required User-Agent, licence of the metadata and of the files, and what may be linked or mirrored. Apple's App Store
review (guideline 5.2.3) will ask for this proof of authorization.

Only legal catalogs are allowed. Shadow libraries (Anna's Archive, Z-Library, LibGen and similar) are excluded, not
even as an intermediary. See [`.claude/rules/sources-and-rights.md`](../../.claude/rules/sources-and-rights.md).

| Source | Access | Phase | Page |
| --- | --- | --- | --- |
| Project Gutenberg | Offline catalog (RDF) and files from a mirror, by rsync | 1 | [Built](project-gutenberg.md) |
| Internet Archive | `advancedsearch.php` and `/metadata/{id}` | 1 | To write |
| Open Library | Monthly dumps; `search.json` and covers within rate limits | 1 (records and covers) | To write |
| DOAB | REST, OAI-PMH, dumps (CC0 metadata) | 2 | To write |
| Standard Ebooks | OPDS (full access for patrons) | 2 | To write |

The terms already known for each source are summarised in the [brief](../brief.md), section 4.
