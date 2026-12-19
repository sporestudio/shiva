"""What a connector reads from a source, before it becomes our catalog.

Every connector returns these types, and ``ingest.loader`` is the only one
that writes them. A connector states facts; it never decides rights.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from catalog.models import ContributorRole


class SourceError(Exception):
    """A source did not answer, or what it sent cannot be trusted."""


@dataclass(frozen=True)
class Person:
    """Somebody named by a source, with the source's own identifier."""

    identifier: str
    name: str
    sort_name: str
    birth_year: int | None = None
    death_year: int | None = None


@dataclass(frozen=True)
class Contribution:
    """The part of a person in an edition, other than writing the work."""

    person: Person
    role: ContributorRole


@dataclass(frozen=True)
class Record:
    """One edition as its source describes it.

    Attributes:
        identifier: The identifier of the edition in the source.
        title: The title of the edition.
        sort_title: The title without its leading article.
        language: ISO 639 code of the text.
        original_language: The language the work was written in; empty when
            the source does not settle it.
        may_be_translated: Whether something in the record speaks of a
            translation. Without a translator the rights are then unknown.
        authors: Who wrote the work.
        contributors: Everybody else with rights of their own.
        subjects: The subjects, as the source writes them.
        url: The page of the edition in the source.
    """

    identifier: str
    title: str
    sort_title: str
    language: str
    original_language: str
    may_be_translated: bool
    authors: tuple[Person, ...]
    contributors: tuple[Contribution, ...]
    subjects: tuple[str, ...]
    url: str

    def as_json(self) -> dict[str, Any]:
        """Return the record as it comes back from a JSON column.

        Returns:
            Lists in place of tuples, so that both sides can be compared.
        """
        data: dict[str, Any] = json.loads(json.dumps(asdict(self)))
        return data


@dataclass(frozen=True)
class CatalogItem:
    """A record with how often it is downloaded, which changes every day."""

    record: Record
    downloads: int = 0
