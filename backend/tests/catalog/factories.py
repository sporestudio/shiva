"""Builders of catalog records with sensible defaults for the tests."""

from __future__ import annotations

import hashlib
from datetime import date
from itertools import count
from typing import TYPE_CHECKING

from django.core.files.base import ContentFile

from catalog.models import Author, Edition, File, Rights, RightsStatus, Source, Work
from catalog.services import index_work

if TYPE_CHECKING:
    from collections.abc import Iterable

identifiers = count(1)


def make_author(name: str = "Jane Austen", death_year: int | None = 1817) -> Author:
    """Create an author, reused when the name already exists."""
    return Author.objects.get_or_create(name=name, defaults={"sort_name": name, "death_year": death_year})[0]


def make_source() -> Source:
    """Create the one source the tests use."""
    return Source.objects.get_or_create(
        slug="test-source",
        defaults={"name": "Test Source", "homepage": "https://example.org", "terms_url": "https://example.org/terms"},
    )[0]


def make_edition(  # noqa: PLR0913 - a builder: every argument is an optional detail
    title: str = "Pride and Prejudice",
    *,
    author: Author | None = None,
    work: Work | None = None,
    language: str = "en",
    rights: dict[str, Rights] | None = None,
    formats: Iterable[str] = ("epub",),
) -> Edition:
    """Create an edition with its work, files and rights per country.

    Args:
        title: Title of the edition, and of the work when it is created.
        author: Author of a new work; Jane Austen by default.
        work: An existing work to add the edition to.
        language: Language of the edition.
        rights: Status per country; free in Spain by default.
        formats: Formats to create a small file for.

    Returns:
        The edition, with its work indexed.
    """
    if work is None:
        work = Work.objects.create(title=title, sort_title=title, first_published=1813, original_language="en")
        work.authors.add(author or make_author())
    edition = Edition.objects.create(
        work=work, title=title, language=language, source=make_source(), source_identifier=str(next(identifiers))
    )
    for country, status in (rights if rights is not None else {"ES": Rights.FREE}).items():
        RightsStatus.objects.create(
            edition=edition, country=country, status=status, reason="For the tests.", calculated_on=date(2026, 12, 19)
        )
    for file_format in formats:
        File.objects.create(
            edition=edition,
            format=file_format,
            content=ContentFile(b"book", name=f"{edition.pk}.{file_format}"),
            size=4,
            checksum=hashlib.sha256(b"book").hexdigest(),
        )
    index_work(work)
    return edition
