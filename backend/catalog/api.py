"""Public endpoints of the catalog: search, book pages, downloads and reports."""

from __future__ import annotations

import hashlib
import logging
from math import ceil
from typing import Annotated, Any, Literal

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import FileResponse, Http404, HttpRequest
from django.shortcuts import get_object_or_404
from django.urls import reverse
from ninja import Query, Router, Schema, Status
from ninja.throttling import AnonRateThrottle
from pydantic import AfterValidator, Field, StringConstraints

from accounts.models import User
from catalog.country import visitor_country
from catalog.models import ContributorRole, FileFormat, Rights, TakedownRequest, Work
from catalog.search import Filters, downloadable_files, search, visible_editions, visible_works, with_details
from catalog.services import report_problem
from config.http import not_shared
from library.services import record_download

logger = logging.getLogger(__name__)
router = Router(tags=["catalog"])

PAGE_SIZE = 20
FEATURED_LIMIT = 6
RELATED_LIMIT = 3
# Per address, counted in the cache for an hour: the form is open to anybody.
REPORT_RATE = "20/h"


class SearchIn(Schema):
    """Filters of a search, as they appear in the address of the page."""

    q: Annotated[str, Field(max_length=200)] = ""
    availability: Literal["free", "copyrighted"] | None = None
    format: FileFormat | None = None
    language: Annotated[str, Field(pattern=r"^[a-z]{2,3}$")] | None = None
    page: Annotated[int, Field(ge=1, le=10_000)] = 1


class BookSummary(Schema):
    """A book in a list. Only ``free`` books can be downloaded.

    ``licence`` is the open licence of the free edition, or an empty string
    when the book is free because it is in the public domain.
    """

    id: int
    title: str
    authors: list[str]
    first_published: int | None
    languages: list[str]
    availability: Rights
    formats: list[FileFormat]
    licence: str


class SearchOut(Schema):
    """A page of results, with the totals of the whole search."""

    items: list[BookSummary]
    total: int
    free_total: int
    page: int
    pages: int
    languages: list[str]


class FileOut(Schema):
    """A file that can be downloaded from the visitor's country."""

    id: int
    format: FileFormat
    size: int
    converted_from: FileFormat | None
    download_url: str


class ContributorOut(Schema):
    """A translator or illustrator."""

    name: str
    role: ContributorRole


class SourceOut(Schema):
    """Where an edition comes from, with its page there and its terms.

    ``notice`` is the text that its licence asks to show with every copy.
    """

    name: str
    url: str
    notice: str
    terms_url: str


class EditionOut(Schema):
    """An edition, with its rights in the visitor's country."""

    id: int
    title: str
    language: str
    year: int | None
    contributors: list[ContributorOut]
    source: SourceOut
    licence: str
    licence_url: str
    rights: Rights
    reason: str
    files: list[FileOut]


class BookOut(BookSummary):
    """Everything the page of a book shows."""

    synopsis: str
    editions: list[EditionOut]
    related: list[BookSummary]


def optional_email(value: str) -> str:
    """Check an email address that may be missing.

    Args:
        value: The address, or an empty string.

    Returns:
        The same value. Django's ``ValidationError`` is not a ``ValueError``,
        so it is turned into one for the 422 answer.

    Raises:
        ValueError: It is not an email address.
    """
    if value:
        try:
            validate_email(value)
        except ValidationError as error:
            raise ValueError(error.message) from error
    return value


class ReportIn(Schema):
    """A problem with a book. The address is optional, and only to answer."""

    reason: TakedownRequest.Reason
    # PostgreSQL cannot store the null character.
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000, pattern=r"^[^\x00]*$")
    ]
    contact_email: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=254), AfterValidator(optional_email)
    ] = ""


def availability_of(editions: list[Any]) -> Rights:
    """Summarise the editions of a work into one status.

    Args:
        editions: Editions prepared by ``with_details``.

    Returns:
        ``free`` when there is something to download, ``copyrighted`` when
        an edition is known to be protected, and ``unknown`` otherwise.
    """
    if any(edition.free_files for edition in editions):
        return Rights.FREE
    statuses = {status.status for edition in editions for status in edition.country_rights}
    return Rights.COPYRIGHTED if Rights.COPYRIGHTED in statuses else Rights.UNKNOWN


def summary(work: Any) -> dict[str, Any]:  # noqa: ANN401 - carries the attributes that with_details adds
    """Build the fields of ``BookSummary``.

    Args:
        work: A work prepared by ``with_details``.

    Returns:
        The values, validated by the response schema.
    """
    editions = work.shown_editions
    formats = {file.format for edition in editions for file in edition.free_files}
    return {
        "id": work.pk,
        "title": work.title,
        "authors": [author.name for author in work.authors.all()],
        "first_published": work.first_published,
        "languages": list(dict.fromkeys(edition.language for edition in editions)),
        "availability": availability_of(editions),
        "formats": [value for value in FileFormat.values if value in formats],
        "licence": next((edition.get_licence_display() for edition in editions if edition.free_files), ""),
    }


def edition_out(edition: Any) -> dict[str, Any]:  # noqa: ANN401 - carries the attributes that with_details adds
    """Build the fields of ``EditionOut``.

    Args:
        edition: An edition prepared by ``with_details``.

    Returns:
        The values, validated by the response schema.
    """
    status = next(iter(edition.country_rights), None)
    order = FileFormat.values
    return {
        "id": edition.pk,
        "title": edition.title,
        "language": edition.language,
        "year": edition.year,
        "contributors": [{"name": person.name, "role": person.role} for person in edition.contributors.all()],
        "source": {
            "name": edition.source.name,
            "url": edition.source_url or edition.source.homepage,
            "notice": edition.source.notice,
            "terms_url": edition.source.terms_url,
        },
        "licence": edition.get_licence_display() if edition.licence else "",
        "licence_url": edition.licence_url,
        "rights": status.status if status else Rights.UNKNOWN,
        "reason": status.reason if status else "We have not checked the rights of this edition in your country yet.",
        "files": [
            {
                "id": file.pk,
                "format": file.format,
                "size": file.size,
                "converted_from": file.converted_from.format if file.converted_from else None,
                "download_url": reverse("api:download_file", args=[file.pk]),
            }
            for file in sorted(edition.free_files, key=lambda file: order.index(file.format))
        ],
    }


@router.get("/books", response=SearchOut, summary="Search the catalog")
@not_shared
def search_books(request: HttpRequest, params: Query[SearchIn]) -> dict[str, Any]:
    """Search by title or author, as seen from the visitor's country.

    Returns:
        One page of books, with the totals of the whole search.
    """
    country = visitor_country(request)
    filters = Filters(params.q, params.availability, params.format, params.language)
    found = search(filters, country)
    total = found.count()
    start = (params.page - 1) * PAGE_SIZE
    # The languages of the query without its filters: the reader can switch
    # from one to another without clearing the filter first.
    languages = (
        visible_editions()
        .filter(work__in=search(Filters(params.q), country).order_by().values("pk"))
        .order_by("language")
        .values_list("language", flat=True)
        .distinct()
    )
    return {
        "items": [summary(work) for work in with_details(found, country)[start : start + PAGE_SIZE]],
        "total": total,
        "free_total": found.filter(is_free=True).count(),  # type: ignore[misc]  # added by search
        "page": params.page,
        "pages": max(1, ceil(total / PAGE_SIZE)),
        "languages": list(languages),
    }


@router.get("/books/featured", response=list[BookSummary], summary="Books for the home page")
@not_shared
def featured_books(request: HttpRequest) -> list[dict[str, Any]]:
    """List the books chosen for the home page that are free for the visitor.

    Returns:
        A few free books; none where nothing is free.
    """
    country = visitor_country(request)
    works = search(Filters(availability="free"), country).filter(is_featured=True)
    return [summary(work) for work in with_details(works, country)[:FEATURED_LIMIT]]


@router.get("/books/{int:book_id}", response=BookOut, summary="One book")
@not_shared
def get_book(request: HttpRequest, book_id: int) -> dict[str, Any]:
    """Return a book with its editions, its rights and its files.

    Returns:
        The book, with other free books by the same authors.
    """
    country = visitor_country(request)
    work: Work = get_object_or_404(with_details(visible_works(), country), pk=book_id)
    related = (
        search(Filters(availability="free"), country)
        .filter(pk__in=Work.objects.filter(authors__in=work.authors.all()).values("pk"))
        .exclude(pk=work.pk)
    )
    data = summary(work)
    return {
        **data,
        "synopsis": work.synopsis,
        "editions": [edition_out(edition) for edition in work.shown_editions],  # type: ignore[attr-defined]  # added by with_details
        "related": [summary(other) for other in with_details(related, country)[:RELATED_LIMIT]],
    }


@router.post(
    "/books/{int:book_id}/reports",
    response={204: None},
    throttle=AnonRateThrottle(REPORT_RATE),
    summary="Report a problem with a book",
)
@not_shared
def report_book(request: HttpRequest, book_id: int, report: ReportIn) -> Status[None]:
    """Send a report to the admin site. It needs no account.

    The session is ignored on purpose: a report is never tied to a reader.

    Returns:
        Nothing: the report cannot be read back.
    """
    report_problem(get_object_or_404(visible_works(), pk=book_id), report.reason, report.message, report.contact_email)
    return Status(204, None)


@router.get("/files/{int:file_id}/download", url_name="download_file", summary="Download a file")
@not_shared
def download_file(request: HttpRequest, file_id: int) -> FileResponse:
    """Send a file, after checking the rights in the visitor's country.

    A file that is not free there, or that a takedown hides, does not exist
    for the visitor: the answer is the same 404. A signed-in reader finds the
    book in their library afterwards; nothing is kept about anybody else.

    Returns:
        The file as an attachment, never stored by shared caches.

    Raises:
        Http404: The file in the storage is not the one that was checked.
    """
    file = get_object_or_404(downloadable_files(visitor_country(request)), pk=file_id)
    content = file.content.open("rb")
    if hashlib.file_digest(content, "sha256").hexdigest() != file.checksum:
        content.close()
        logger.error("The file %s is not the one that was checked.", file.pk)
        raise Http404
    content.seek(0)
    if isinstance(request.user, User):
        record_download(request.user, file)
    return FileResponse(content, as_attachment=True, filename=f"{file.edition.title}.{file.format}")
