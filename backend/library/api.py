"""Endpoints of "My library". A reader only ever reaches their own shelves."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Router, Schema, Status
from ninja.security import django_auth

from accounts.services import reader
from catalog.api import BookSummary, summary
from catalog.country import visitor_country
from catalog.models import FileFormat
from catalog.search import visible_works, with_details
from config.http import not_shared
from library.models import LibraryEntry, Shelf
from library.services import put_on_shelf, take_off_shelf

router = Router(tags=["library"], auth=django_auth)


class EntryOut(Schema):
    """A book on a shelf, as it is for the reader's country today.

    ``format`` is the last format downloaded, only on the Downloaded shelf.
    """

    shelf: Shelf
    format: FileFormat | None
    changed_at: datetime
    book: BookSummary


class ShelvesOut(Schema):
    """The shelves where the reader has one book."""

    shelves: list[Shelf]


@router.get("/library", response=list[EntryOut], summary="Every shelf of the reader")
@not_shared
def get_library(request: HttpRequest) -> list[dict[str, Any]]:
    """List the books of the reader, the last change first.

    It is not paginated: the page counts and searches the shelves on its own,
    and one person fills them by hand. A book that a takedown hides is left
    out, and comes back if the takedown is undone.

    Returns:
        The entries of every shelf.
    """
    entries = list(LibraryEntry.objects.filter(user=reader(request)))
    works = with_details(visible_works(), visitor_country(request)).in_bulk({entry.work_id for entry in entries})
    return [
        {
            "shelf": entry.shelf,
            "format": entry.format or None,
            "changed_at": entry.changed_at,
            "book": summary(works[entry.work_id]),
        }
        for entry in entries
        if entry.work_id in works
    ]


@router.get("/library/books/{int:book_id}", response=ShelvesOut, summary="Where the reader has a book")
@not_shared
def get_shelves(request: HttpRequest, book_id: int) -> dict[str, Any]:
    """Tell on which shelves a book is, for the buttons of its page.

    Returns:
        The shelves; none for a book that the reader never kept.
    """
    entries = LibraryEntry.objects.filter(user=reader(request), work=book_id)
    return {"shelves": list(entries.values_list("shelf", flat=True))}


@router.put("/library/books/{int:book_id}/{shelf}", response={204: None}, summary="Keep a book")
@not_shared
def keep_book(request: HttpRequest, book_id: int, shelf: Literal["to_read", "alert"]) -> Status[None]:
    """Save a book for later, or ask for an alert when it becomes free.

    Returns:
        Nothing, also when it was already there.
    """
    put_on_shelf(reader(request), get_object_or_404(visible_works(), pk=book_id), Shelf(shelf))
    return Status(204, None)


@router.delete("/library/books/{int:book_id}/{shelf}", response={204: None}, summary="Remove a book")
@not_shared
def remove_book(request: HttpRequest, book_id: int, shelf: Shelf) -> Status[None]:
    """Remove a book from one shelf.

    Returns:
        Nothing, also when it was not there.
    """
    take_off_shelf(reader(request), book_id, shelf)
    return Status(204, None)
