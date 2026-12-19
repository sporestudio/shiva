"""Writes the records of a source into the catalog.

A record is compared with what the source said the last time, kept in
``Edition.source_record``. Only what the source changed is applied, so a
correction made in the admin site survives the next night. What an admin
changed is in ``corrected_fields``, and it survives a change of the source too.
"""

from __future__ import annotations

from itertools import batched
from typing import TYPE_CHECKING, Any

from django.db import transaction
from django.db.models import Exists, F, OuterRef
from django.utils import timezone

from catalog.models import Author, AuthorIdentity, Contributor, Edition, Work
from catalog.services import index_work, refresh_popularity, refresh_work
from ingest.records import SourceError

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import date

    from catalog.models import Source
    from ingest.records import CatalogItem, Person, Record

# Small, because the books that change are locked until their batch ends.
BATCH = 100
# A catalog that loses more books than this in a night is taken for a broken one.
SMALL_LOSS = 100
WORK_FIELDS = ("title", "sort_title", "original_language", "subjects")
EDITION_FIELDS = ("title", "language", "may_be_translated")


def load_catalog(source: Source, items: Iterable[CatalogItem], on: date) -> dict[str, int]:
    """Bring the editions of a source up to date with its whole catalog.

    Args:
        source: The source.
        items: Every book of its catalog: the ones missing are hidden.
        on: The date to decide the rights for.

    Returns:
        How many editions are new, changed, the same and hidden.
    """
    totals = {"created": 0, "updated": 0, "unchanged": 0, "hidden": 0}
    seen: set[str] = set()
    for batch in batched(items, BATCH):
        with transaction.atomic():
            load_batch(source, batch, on, totals)
        seen.update(item.record.identifier for item in batch)
    totals["hidden"] = hide_withdrawn(source, seen)
    refresh_popularity()
    source.last_synced_at = timezone.now()
    source.save(update_fields=["last_synced_at"])
    return totals


def load_batch(source: Source, batch: tuple[CatalogItem, ...], on: date, totals: dict[str, int]) -> None:
    """Load some records, looking their editions up together.

    Args:
        source: The source.
        batch: The records.
        on: The date to decide the rights for.
        totals: The counters to add to.
    """
    known = {
        edition.source_identifier: edition
        for edition in Edition.objects.filter(
            source=source, source_identifier__in=[item.record.identifier for item in batch]
        )
    }
    moved = []
    for item in batch:
        edition = known.get(item.record.identifier)
        if edition is not None and edition.source_record == item.record.as_json():
            totals["unchanged"] += 1
        else:
            totals["created" if edition is None else "updated"] += 1
            edition = load_record(source, edition, item.record, on)
        if edition.source_downloads != item.downloads:
            edition.source_downloads = item.downloads
            moved.append(edition)
    Edition.objects.bulk_update(moved, ["source_downloads"])


def load_record(source: Source, known: Edition | None, record: Record, on: date) -> Edition:
    """Create an edition, or apply what changed in its record.

    The rows are locked and only some columns are written, so a takedown made
    meanwhile in the admin site is never written over.

    Args:
        source: The source.
        known: The edition, or None when it is new.
        record: What the source says now.
        on: The date to decide the rights for.

    Returns:
        The edition, saved, with its rights and its work indexed.
    """
    now = record.as_json()
    if known is None:
        edition = create_edition(source, record)
        before: dict[str, Any] = {}
    else:
        edition = Edition.objects.select_for_update().get(pk=known.pk)
        edition.work = Work.objects.select_for_update().get(pk=edition.work_id)
        before = edition.source_record
        update_fields(edition.work, WORK_FIELDS, before, now)
        edition.source_url, edition.source_record = record.url, now
        update_fields(edition, EDITION_FIELDS, before, now, "source_url", "source_record")
    update_authors(edition, source, record, before, on)
    update_contributors(edition, record, before)
    refresh_work(edition.work, on)
    return edition


def create_edition(source: Source, record: Record) -> Edition:
    """Create an edition, in a work of its own or in the one it belongs to.

    Args:
        source: The source.
        record: What the source says.

    Returns:
        The edition, without its authors and contributors.
    """
    work = find_work(source, record)
    if work is None:
        work = Work.objects.create(**{name: getattr(record, name) for name in WORK_FIELDS if name != "subjects"})
        work.subjects = list(record.subjects)
        work.save(update_fields=["subjects"])
    elif not work.original_language and "original_language" not in work.corrected_fields:
        work.original_language = record.original_language
        work.save(update_fields=["original_language"])
    return Edition.objects.create(
        work=work,
        source=source,
        source_identifier=record.identifier,
        source_url=record.url,
        source_record=record.as_json(),
        # The same text with another number: if one was taken down, so is this.
        hidden_at=timezone.now() if is_hidden(work, record.language) else None,
        **{name: getattr(record, name) for name in EDITION_FIELDS},
    )


def is_hidden(work: Work, language: str) -> bool:
    """Tell whether an edition of a work in a language was hidden.

    Args:
        work: The work.
        language: The language of the edition.

    Returns:
        Whether a new edition has to be hidden too, until an admin shows it.
    """
    return work.editions.filter(language=language).exclude(hidden_at=None).exists()


def update_fields(
    item: Work | Edition, names: tuple[str, ...], before: dict[str, Any], now: dict[str, Any], *others: str
) -> None:
    """Write what the source changed, where ours still said the same as it.

    A field that the previous record did not have is only filled in if empty.

    Args:
        item: The work or the edition, locked.
        names: The fields that the record also has.
        before: The previous record.
        now: The record of today.
        others: More fields to save, already set.
    """
    changed = []
    for name in names:
        ours = getattr(item, name)
        untouched = ours == before[name] if name in before else not ours
        if untouched and ours != now[name] and name not in item.corrected_fields:
            setattr(item, name, now[name])
            changed.append(name)
    item.save(update_fields=[*changed, *others])


def update_authors(edition: Edition, source: Source, record: Record, before: dict[str, Any], on: date) -> None:
    """Bring in the authors that the source added, and drop the ones it removed.

    Args:
        edition: The edition, with its work locked.
        source: The source.
        record: What the source says now.
        before: The previous record.
        on: The date to decide the rights for.
    """
    named = {person["identifier"] for person in before.get("authors", [])}
    corrected = "authors" in edition.work.corrected_fields
    if corrected and not edition.work.authors.exists():
        return  # Nobody is right, says an admin. Next to others, one more only closes the book.
    for person in record.authors:
        if person.identifier == "" and "" in named:
            continue  # Nothing tells who it is: it was created the first time.
        author = load_author(source, person, on)
        if person.identifier not in named:
            edition.work.authors.add(author)
    gone = named - {person.identifier for person in record.authors}
    # Another edition may still name them: the work then keeps everybody.
    if gone and not edition.work.editions.exclude(pk=edition.pk).exists():
        # Nor does a new identifier take away an author that an admin corrected.
        authors = Author.objects.filter(identities__source=source, identities__identifier__in=gone, corrected_fields=[])
        edition.work.authors.remove(*(() if corrected else authors))


def update_contributors(edition: Edition, record: Record, before: dict[str, Any]) -> None:
    """Apply the changes of the source to the contributors, one by one.

    Args:
        edition: The edition, locked.
        record: What the source says now.
        before: The previous record.
    """
    old = {
        (entry["person"]["name"], entry["role"]): entry["person"]["death_year"]
        for entry in before.get("contributors", [])
    }
    new = {(entry.person.name, str(entry.role)): entry.person.death_year for entry in record.contributors}
    for (name, role), death_year in new.items():
        if (name, role) not in old:
            Contributor.objects.get_or_create(
                edition=edition, name=name, role=role, defaults={"death_year": death_year}
            )
        elif death_year != old[name, role]:
            edition.contributors.filter(name=name, role=role, death_year=old[name, role]).update(death_year=death_year)
    for name, role in old.keys() - new.keys():
        # With another year it was corrected here: it stays, even under an old name.
        edition.contributors.filter(name=name, role=role, death_year=old[name, role]).delete()


def load_author(source: Source, person: Person, on: date) -> Author:
    """Find or create an author, and apply the years that the source changed.

    Args:
        source: The source.
        person: The author as the source describes them.
        on: The date to decide the rights for.

    Returns:
        The author.
    """
    years = {"birth_year": person.birth_year, "death_year": person.death_year}
    identity = AuthorIdentity.objects.filter(source=source, identifier=person.identifier).first()
    if identity is None or not person.identifier:
        author = find_author(source, person) or Author.objects.create(
            name=person.name, sort_name=person.sort_name, **years
        )
        if person.identifier:
            AuthorIdentity.objects.create(author=author, source=source, identifier=person.identifier, **years)
        return author
    author = Author.objects.select_for_update().get(pk=identity.author_id)
    before = {name: getattr(identity, name) for name in years}
    if before != years:
        # A year corrected here no longer says what the source said: it stays.
        for name, year in years.items():
            if getattr(author, name) == before[name] and name not in author.corrected_fields:
                setattr(author, name, year)
            setattr(identity, name, year)
        if author.birth_year and author.death_year and author.death_year < author.birth_year:
            author.birth_year = None  # Only the death decides the rights.
        identity.save()
        author.save(update_fields=list(years))
        for work in author.works.all():
            refresh_work(work, on)
    return author


def find_author(source: Source, person: Person) -> Author | None:
    """Find an author that came from somewhere else, such as the admin site.

    Args:
        source: The source.
        person: The author as the source describes them.

    Returns:
        Somebody with the same name and years. Without a year of death it
        could be anybody, and two people of one source are never the same.
    """
    if person.death_year is None:
        return None
    same = Author.objects.filter(sort_name=person.sort_name, birth_year=person.birth_year, death_year=person.death_year)
    return same.exclude(identities__source=source).first()


def find_work(source: Source, record: Record) -> Work | None:
    """Find the work of a new edition: the same title by the same authors.

    Args:
        source: The source.
        record: The edition. Without authors there is nothing to be sure of.

    Returns:
        The work, locked, or None when it is not in the catalog yet. A hidden
        one goes first, and then one with a hidden edition in the same
        language: the new edition has to be hidden too.
    """
    wanted = {author_of(source, person) for person in record.authors}
    if not wanted or None in wanted:
        return None
    hidden = Edition.objects.filter(work=OuterRef("pk"), language=record.language).exclude(hidden_at=None)
    candidates = (
        Work.objects.filter(authors=min(filter(None, wanted)), title__iexact=record.title)
        .alias(has_hidden=Exists(hidden))
        .order_by(F("hidden_at").desc(nulls_last=True), "-has_hidden", "pk")
    )
    found = next((work.pk for work in candidates if set(work.authors.values_list("pk", flat=True)) == wanted), None)
    found = found or find_corrected_work(source, record)
    return Work.objects.select_for_update().get(pk=found) if found else None


def find_corrected_work(source: Source, record: Record) -> int | None:
    """Find a work by what the source said, when an admin has changed it since.

    Args:
        source: The source.
        record: The new edition.

    Returns:
        The key of the work that has another edition with the same title and
        authors in the source, a hidden one first.
    """
    wanted = {person.identifier for person in record.authors}
    editions = Edition.objects.filter(source=source, source_record__title__iexact=record.title).exclude(
        work__corrected_fields=[]
    )
    for edition in editions.order_by(F("work__hidden_at").desc(nulls_last=True), "pk"):
        if {person["identifier"] for person in edition.source_record["authors"]} == wanted:
            return edition.work_id
    return None


def author_of(source: Source, person: Person) -> int | None:
    """Return the key of an author we already have.

    Args:
        source: The source.
        person: The author as the source describes them.

    Returns:
        The key, or None when the author is new.
    """
    identity = AuthorIdentity.objects.filter(source=source, identifier=person.identifier).first()
    if identity is not None and person.identifier:
        return identity.author_id
    author = find_author(source, person)
    return author.pk if author else None


def hide_withdrawn(source: Source, seen: set[str]) -> int:
    """Hide the editions that the source no longer publishes.

    A source may withdraw a book because of its rights. It stays hidden if it
    comes back: only an admin shows it again.

    Args:
        source: The source.
        seen: The identifiers in its whole catalog of today.

    Returns:
        How many editions were hidden.

    Raises:
        SourceError: Too many are missing: the catalog must be incomplete.
    """
    known = dict(Edition.objects.filter(source=source, hidden_at=None).values_list("source_identifier", "pk"))
    missing = [pk for identifier, pk in known.items() if identifier not in seen]
    if len(missing) > max(SMALL_LOSS, len(known) // 100):
        msg = f"{len(missing)} of {len(known)} books are missing from the catalog of {source}: nothing was hidden."
        raise SourceError(msg)
    withdrawn = Edition.objects.filter(pk__in=missing, hidden_at=None).defer("source_record").select_related("work")
    works = {edition.work for edition in withdrawn}
    hidden = withdrawn.update(hidden_at=timezone.now())
    for work in works:
        index_work(work)
    return hidden
