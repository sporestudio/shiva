"""Writes the records of a source into the catalog.

A record is compared with what the source said the last time, kept in
``Edition.source_record``. Only what the source changed is applied, so a
correction made in the admin site survives the next night.
"""

from __future__ import annotations

from itertools import batched
from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone

from catalog.models import Author, AuthorIdentity, Contributor, Edition, Work
from catalog.services import index_work, refresh_work
from ingest.records import SourceError

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import date

    from catalog.models import Source
    from ingest.records import CatalogItem, Person, Record

BATCH = 500
# A catalog that loses more books than this in a night is taken for a broken one.
SMALL_LOSS = 100
WORK_FIELDS = ("title", "sort_title", "original_language", "subjects")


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
        ).select_related("work")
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


def load_record(source: Source, edition: Edition | None, record: Record, on: date) -> Edition:
    """Create an edition, or apply what changed in its record.

    Args:
        source: The source.
        edition: The edition, or None when it is new.
        record: What the source says now.
        on: The date to decide the rights for.

    Returns:
        The edition, saved, with its rights and its work indexed.
    """
    authors = [load_author(source, person, on) for person in record.authors]
    if edition is None:
        work = find_work(record, authors) or Work()
        edition = Edition(source=source, source_identifier=record.identifier, work=work)
    work = edition.work
    before, now = edition.source_record, record.as_json()
    changed = {name for name in now if name not in before or before[name] != now[name]}

    # The work may join other editions, or have been corrected by hand: only
    # what is empty, or still says what this source said, is replaced.
    for name in WORK_FIELDS:
        current = getattr(work, name)
        if name in changed and (not current or current == before.get(name)):
            setattr(work, name, now[name])
    work.save()
    if "authors" in changed:
        if work.editions.exclude(pk=edition.pk).exists():
            work.authors.add(*authors)
        else:
            work.authors.set(authors)

    edition.work = work
    for name, value in (("title", record.title), ("language", record.language)):
        if name in changed:
            setattr(edition, name, value)
    edition.source_url = record.url
    edition.source_record = now
    edition.save()
    if "contributors" in changed:
        edition.contributors.all().delete()
        Contributor.objects.bulk_create(
            Contributor(edition=edition, name=entry.person.name, role=entry.role, death_year=entry.person.death_year)
            for entry in record.contributors
        )
    refresh_work(work, on)
    return edition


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
    identity = (
        AuthorIdentity.objects.filter(source=source, identifier=person.identifier).select_related("author").first()
    )
    if identity is None:
        # An author without years could be anybody with the same name.
        author = Author.objects.filter(sort_name=person.sort_name, **years).first() if person.death_year else None
        author = author or Author.objects.create(name=person.name, sort_name=person.sort_name, **years)
        AuthorIdentity.objects.create(author=author, source=source, identifier=person.identifier, **years)
        return author
    author = identity.author
    changed = [name for name, year in years.items() if getattr(identity, name) != year]
    if changed:
        for name in changed:
            setattr(identity, name, years[name])
            setattr(author, name, years[name])
        if author.birth_year and author.death_year and author.death_year < author.birth_year:
            author.birth_year = None  # One of them was corrected here; only the death decides rights.
        identity.save()
        author.save()
        for work in author.works.all():
            refresh_work(work, on)
    return author


def find_work(record: Record, authors: list[Author]) -> Work | None:
    """Find the work of a new edition: the same title by the same authors.

    Args:
        record: The edition.
        authors: Its authors. Without them there is nothing to be sure of.

    Returns:
        The work, or None when it is not in the catalog yet.
    """
    if not authors:
        return None
    candidates = Work.objects.filter(authors=authors[0], title__iexact=record.title).prefetch_related("authors")
    wanted = {author.pk for author in authors}
    return next((work for work in candidates if {author.pk for author in work.authors.all()} == wanted), None)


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
    known = dict(Edition.objects.filter(source=source).values_list("source_identifier", "pk"))
    missing = [pk for identifier, pk in known.items() if identifier not in seen]
    if len(missing) > max(SMALL_LOSS, len(known) // 10):
        msg = f"{len(missing)} of {len(known)} books are missing from the catalog of {source}: nothing was hidden."
        raise SourceError(msg)
    withdrawn = Edition.objects.filter(pk__in=missing, hidden_at=None).select_related("work")
    works = {edition.work for edition in withdrawn}
    hidden = withdrawn.update(hidden_at=timezone.now())
    for work in works:
        index_work(work)
    return hidden
