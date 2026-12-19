"""Queries over the catalog: what is visible, what is free, and search.

Every query that reaches a reader starts from ``visible_works`` or
``downloadable_files``, so a takedown or a change of rights has one place to
act on.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Exists, OuterRef, Prefetch, Q

from catalog.models import Edition, File, Rights, RightsStatus, Work
from catalog.text import normalize

if TYPE_CHECKING:
    from django.db.models import QuerySet

type Availability = Literal["free", "copyrighted"]


@dataclass(frozen=True)
class Filters:
    """What the reader narrowed the search to; None or empty means any."""

    query: str = ""
    availability: Availability | None = None
    file_format: str | None = None
    language: str | None = None


def visible_editions() -> QuerySet[Edition]:
    """Return the editions that no takedown hides.

    Returns:
        The editions that may be shown, whatever their rights.
    """
    return Edition.objects.filter(hidden_at=None, work__hidden_at=None)


def visible_works() -> QuerySet[Work]:
    """Return the works that have something to show.

    Returns:
        The works that are not hidden and have a visible edition.
    """
    return Work.objects.filter(Exists(visible_editions().filter(work=OuterRef("pk"))))


def downloadable_files(country: str) -> QuerySet[File]:
    """Return the files a visitor from a country may download.

    Args:
        country: The country of the visitor; an empty string matches nothing.

    Returns:
        The files of editions that are free there, with no takedown on the
        file, the file it was converted from, the edition or the work.
    """
    free = RightsStatus.objects.filter(edition=OuterRef("edition"), country=country, status=Rights.FREE)
    return File.objects.filter(
        Exists(free),
        hidden_at=None,
        converted_from__hidden_at=None,
        edition__hidden_at=None,
        edition__work__hidden_at=None,
    ).select_related("edition__source", "converted_from")


def matching(works: QuerySet[Work], query: str) -> QuerySet[Work]:
    """Narrow works to the ones a query describes, best matches first.

    Every word has to appear in the titles or the authors. Only when nothing
    does, the search tolerates typos, so a correct query gets no noise.

    Args:
        works: The works to search in.
        query: What the reader typed.

    Returns:
        The matching works; all of them when the query has no words. The ones
        with that very title go first, then the ones with its whole words
        ("emma" is also in "dilemma"), and then the most read.
    """
    text = normalize(query)
    by_popularity = ("-popularity", "sort_title", "pk")
    if not text:
        return works.order_by(*by_popularity)
    words = text.split()
    found = works.filter(*(Q(search_text__contains=word) for word in words))
    if found.exists():
        return found.alias(
            same_title=Q(title__iexact=query.strip()),
            # A normalised word has no characters with a meaning in a pattern.
            whole_words=Q(*(Q(search_text__regex=rf"\m{word}\M") for word in words)),
        ).order_by("-same_title", "-whole_words", *by_popularity)
    similar = works.filter(search_text__trigram_word_similar=text)
    return similar.alias(similarity=TrigramWordSimilarity(text, "search_text")).order_by("-similarity", *by_popularity)


def search(filters: Filters, country: str) -> QuerySet[Work]:
    """Search the catalog as seen from a country.

    Args:
        filters: The query and the filters.
        country: The country of the visitor.

    Returns:
        The works in order, each with ``is_free`` set. The language and the
        format have to be met by the same edition.
    """
    files = downloadable_files(country).filter(edition__work=OuterRef("pk"))
    works = visible_works()
    if filters.language:
        works = works.filter(
            Exists(visible_editions().filter(work=OuterRef("pk"), language=filters.language)),
        )
        files = files.filter(edition__language=filters.language)
    works = works.annotate(is_free=Exists(files))
    if filters.availability:
        works = works.filter(is_free=filters.availability == "free")
    if filters.file_format:
        works = works.filter(Exists(files.filter(format=filters.file_format)))
    return matching(works, filters.query)


def with_details(works: QuerySet[Work], country: str) -> QuerySet[Work]:
    """Prefetch what a book card or page shows, in a fixed number of queries.

    Args:
        works: The works to show.
        country: The country of the visitor.

    Returns:
        The works with ``shown_editions``; each edition has
        ``country_rights`` (none or one) and ``free_files``.
    """
    editions = visible_editions().defer("source_record").select_related("source")
    return works.prefetch_related(
        "authors",
        Prefetch(
            "editions",
            editions.prefetch_related(
                "contributors",
                Prefetch("rights", RightsStatus.objects.filter(country=country), to_attr="country_rights"),
                Prefetch("files", downloadable_files(country).order_by("pk"), to_attr="free_files"),
            ),
            to_attr="shown_editions",
        ),
    )
