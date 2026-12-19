"""The personal shelf of a reader with an account."""

from __future__ import annotations

from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import Q

from catalog.models import FileFormat, Work


class Shelf(models.TextChoices):
    """The three lists of "My library"."""

    DOWNLOADED = "downloaded", "Downloaded"
    TO_READ = "to_read", "To read"
    ALERT = "alert", "Alert"


class LibraryEntry(models.Model):
    """A book on a shelf of a reader.

    It is personal data: it belongs to the reader, goes away with the account
    and is not in the admin site on purpose.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="library")
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="+")
    shelf = models.CharField(max_length=10, choices=Shelf)
    format = models.CharField(
        max_length=10, choices=FileFormat, blank=True, help_text="The last one downloaded; empty on other shelves."
    )
    changed_at = models.DateTimeField(auto_now=True)

    class Meta:
        """A book is at most once on each shelf; only downloads have a format."""

        verbose_name_plural = "library entries"
        ordering: ClassVar[list[str]] = ["-changed_at", "-pk"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["user", "shelf", "work"], name="library_unique_work_on_shelf"),
            models.CheckConstraint(
                condition=Q(shelf=Shelf.DOWNLOADED) ^ Q(format=""), name="library_format_only_when_downloaded"
            ),
        ]

    def __str__(self) -> str:
        """Return the book and the shelf."""
        return f"{self.work} ({self.get_shelf_display()})"
