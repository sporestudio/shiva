"""What happens on the shelves of a reader."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction

from library.models import LibraryEntry, Shelf

if TYPE_CHECKING:
    from accounts.models import User
    from catalog.models import File, Work


@transaction.atomic
def record_download(user: User, file: File) -> None:
    """Put a book on the Downloaded shelf, with the format and the date.

    The reader has it now, so it leaves the other shelves.

    Args:
        user: The reader who downloads.
        file: The file they download.
    """
    work = file.edition.work_id
    LibraryEntry.objects.filter(user=user, work=work).exclude(shelf=Shelf.DOWNLOADED).delete()
    LibraryEntry.objects.update_or_create(
        user=user, work_id=work, shelf=Shelf.DOWNLOADED, defaults={"format": file.format}
    )


def put_on_shelf(user: User, work: Work, shelf: Shelf) -> None:
    """Save a book for later or ask for an alert. Doing it twice changes nothing.

    Args:
        user: The reader.
        work: The book.
        shelf: ``TO_READ`` or ``ALERT``: only a download reaches Downloaded.
    """
    LibraryEntry.objects.get_or_create(user=user, work=work, shelf=shelf)


def take_off_shelf(user: User, work_id: int, shelf: Shelf) -> None:
    """Remove a book from one shelf, if it was there.

    Args:
        user: The reader.
        work_id: The book, which may be hidden or gone from the catalog.
        shelf: The shelf to take it from.
    """
    LibraryEntry.objects.filter(user=user, work=work_id, shelf=shelf).delete()
