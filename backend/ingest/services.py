"""The nightly work of a source, shared by the task and the command."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from django.db import connection
from django.utils import timezone

from catalog.services import refresh_outdated_rights
from ingest import gutenberg
from ingest.files import copy_files
from ingest.files import recheck_files as recheck_batch
from ingest.loader import load_catalog
from ingest.records import SourceError

if TYPE_CHECKING:
    from collections.abc import Iterator

logger = logging.getLogger(__name__)

# Any number that no other lock uses. The ingest and the recheck share it: both
# ask VirusTotal, which counts the requests of each minute.
GUTENBERG_LOCK = 1971


class AlreadyRunningError(SourceError):
    """Another process is fetching or checking files."""


@contextmanager
def only_one(lock: int) -> Iterator[None]:
    """Hold a lock of PostgreSQL, shared by every container.

    It goes away with the connection, so a process that dies leaves nothing
    to clean up.

    Args:
        lock: The number of the lock.

    Yields:
        Nothing, while the lock is held.

    Raises:
        AlreadyRunningError: Somebody else holds it.
    """
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [lock])
        [is_ours] = cursor.fetchone()
        if not is_ours:
            msg = "The ingest or the recheck is already running in another process."
            raise AlreadyRunningError(msg)
        try:
            yield
        finally:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [lock])


def ingest_gutenberg(files: int, catalog: Path | None = None) -> dict[str, int]:
    """Read the catalog of Project Gutenberg, then copy some of its books.

    It can be repeated at any time: what is already there is not written
    again.

    Args:
        files: How many books to copy, the most read first.
        catalog: A copy of the offline catalog; by default it is fetched.

    Returns:
        What was done, in numbers.
    """
    today = timezone.localdate()
    with only_one(GUTENBERG_LOCK), TemporaryDirectory(prefix="shiva-") as folder:
        source = gutenberg.source()
        path = catalog or gutenberg.fetch_catalog(Path(folder))
        totals = load_catalog(source, gutenberg.read_catalog(path), today)
        totals["rights refreshed"] = refresh_outdated_rights(today)
        totals["files copied"] = copy_files(source, gutenberg.fetch_books, files)
    logger.info("Project Gutenberg: %s", totals)
    return totals


def recheck_files(files: int) -> dict[str, int]:
    """Check again some of the files that readers can download.

    Args:
        files: How many, the ones checked longest ago first.

    Returns:
        What was done, in numbers.
    """
    with only_one(GUTENBERG_LOCK):
        totals = recheck_batch(files)
    logger.info("Files: %s", totals)
    return totals
