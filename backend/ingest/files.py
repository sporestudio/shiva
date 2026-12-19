"""Copies the files of free editions into our own storage."""

from __future__ import annotations

import hashlib
import logging
import zipfile
import zlib
from datetime import timedelta
from itertools import batched
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from django.core.files import File as DjangoFile
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from catalog.models import Edition, File, FileFormat, Rights, RightsStatus
from catalog.search import visible_editions

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from django.db.models import QuerySet

    from catalog.models import Source

    type Fetch = Callable[[Iterable[str], Path], dict[str, Path]]

logger = logging.getLogger(__name__)

BATCH = 50
RETRY_AFTER = timedelta(days=30)
MAX_UNPACKED = 1024**3


def editions_to_copy(source: Source) -> QuerySet[Edition]:
    """Return the editions whose EPUB is worth copying, the most read first.

    Args:
        source: The source.

    Returns:
        Visible editions, free in some country, without an EPUB of ours. One
        that the source did not have is asked for again after a month.
    """
    free = RightsStatus.objects.filter(edition=OuterRef("pk"), status=Rights.FREE)
    copied = File.objects.filter(edition=OuterRef("pk"), format=FileFormat.EPUB)
    due = Q(files_checked_at=None) | Q(files_checked_at__lt=timezone.now() - RETRY_AFTER)
    return (
        visible_editions()
        .filter(due, Exists(free), ~Exists(copied), source=source)
        .order_by("-source_downloads", "pk")
        .defer("source_record")
    )


def copy_files(source: Source, fetch: Fetch, limit: int) -> int:
    """Copy the missing EPUBs of a source.

    Args:
        source: The source.
        fetch: The function of the connector that brings files to a folder.
        limit: How many editions to ask for.

    Returns:
        How many files were stored.
    """
    stored = 0
    for batch in batched(editions_to_copy(source)[:limit], BATCH):
        with TemporaryDirectory(prefix="shiva-") as folder:
            paths = fetch([edition.source_identifier for edition in batch], Path(folder))
            for edition in batch:
                path = paths.get(edition.source_identifier)
                if path is not None and is_epub(path):
                    store(edition, path)
                    stored += 1
                else:
                    logger.warning("No valid EPUB of %s %s.", source, edition.source_identifier)
        Edition.objects.filter(pk__in=[edition.pk for edition in batch]).update(files_checked_at=timezone.now())
    return stored


def store(edition: Edition, path: Path) -> None:
    """Save the EPUB of an edition in our storage.

    Args:
        edition: The edition.
        path: The file, already checked.
    """
    with path.open("rb") as content:
        checksum = hashlib.file_digest(content, "sha256").hexdigest()
        content.seek(0)
        File.objects.create(
            edition=edition,
            format=FileFormat.EPUB,
            content=DjangoFile(content, name=path.name),
            size=path.stat().st_size,
            checksum=checksum,
        )


def is_epub(path: Path) -> bool:
    """Check that a file is a whole EPUB, whatever its name says.

    Args:
        path: The file.

    Returns:
        False when it is another thing, is cut short, or would fill the disk
        of whoever opens it.
    """
    try:
        with zipfile.ZipFile(path) as book:
            if sum(entry.file_size for entry in book.infolist()) > MAX_UNPACKED:
                return False
            return book.read("mimetype").strip() == b"application/epub+zip" and book.testzip() is None
    except (zipfile.BadZipFile, KeyError, EOFError, NotImplementedError, RuntimeError, zlib.error):
        return False
