"""Copies the files of free editions into our own storage, once they are checked.

Every file waits in the quarantine. This process never opens one: it only
reads the reports of the inspector.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
from datetime import timedelta
from itertools import batched
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.files import File as DjangoFile
from django.db.models import Exists, F, OuterRef, Q
from django.utils import timezone

from catalog.models import Edition, File, FileFormat, Rights, RightsStatus
from catalog.search import visible_editions
from ingest.quarantine import inspect, quarantine
from ingest.virustotal import VirusTotal, VirusTotalError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path

    from django.db.models import QuerySet

    from catalog.models import Source
    from inspector.service import Report

    type Fetch = Callable[[Iterable[str], Path], dict[str, Path]]

logger = logging.getLogger(__name__)

BATCH = 50
RETRY_AFTER = timedelta(days=30)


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
    """Copy the missing EPUBs of a source that pass every check.

    Args:
        source: The source.
        fetch: The function of the connector that brings files to a folder.
        limit: How many editions to ask for.

    Returns:
        How many files were stored. The rest waits for another night when
        VirusTotal does not answer.
    """
    stored = 0
    antivirus = Antivirus()
    for batch in batched(editions_to_copy(source)[:limit], BATCH):
        with quarantine() as folder:
            paths = fetch([edition.source_identifier for edition in batch], folder)
            reports = inspect(folder, {key: (path, FileFormat.EPUB) for key, path in paths.items()})
            for edition in batch:
                path = paths.get(edition.source_identifier)
                if path is None:
                    problem = "The source does not have the file."
                else:
                    checksum = checksum_of(path)
                    try:
                        problem = find_problem(
                            edition, FileFormat.EPUB, reports[edition.source_identifier], checksum, antivirus
                        )
                    except VirusTotalError as error:
                        logger.warning("No more files are copied today. %s", error)
                        return stored
                    if not problem:
                        store(edition, path, checksum)
                        stored += 1
                if problem:
                    logger.warning("%s %s was refused: %s", source, edition.source_identifier, problem)
                note(edition, problem)
    return stored


def recheck_files(limit: int) -> dict[str, int]:
    """Check again the files that readers can download, the oldest check first.

    The programs of VirusTotal learn, our own checks change, and a disk can
    fail. A file that does not pass is hidden.

    Args:
        limit: How many files.

    Returns:
        What was done, in numbers.
    """
    totals = {"files checked": 0, "files hidden": 0}
    antivirus = Antivirus()
    files = (
        File.objects.filter(hidden_at=None)
        .select_related("edition")
        .order_by(F("inspected_at").asc(nulls_first=True), "pk")
    )
    for batch in batched(files[:limit], BATCH):
        with quarantine() as folder:
            copies = {str(file.pk): path for file in batch if (path := take_out(file, folder)) is not None}
            reports = inspect(
                folder, {str(file.pk): (folder / str(file.pk), file.format) for file in batch if str(file.pk) in copies}
            )
            for file in batch:
                path = copies.get(str(file.pk))
                if path is None:
                    problem = "The file is not in the storage."
                elif (checksum := checksum_of(path)) != file.checksum:
                    problem = "The file changed in the storage."
                else:
                    try:
                        problem = find_problem(file.edition, file.format, reports[str(file.pk)], checksum, antivirus)
                    except VirusTotalError as error:
                        logger.warning("No more files are checked today. %s", error)
                        return totals
                now = timezone.now()
                File.objects.filter(pk=file.pk).update(inspected_at=now)
                Edition.objects.filter(pk=file.edition_id).update(file_problem=problem)
                totals["files checked"] += 1
                if problem:
                    logger.error("The file %s was hidden: %s", file.pk, problem)
                    File.objects.filter(pk=file.pk, hidden_at=None).update(hidden_at=now)
                    totals["files hidden"] += 1
    return totals


class Antivirus:
    """VirusTotal, when there is a key for it."""

    def __init__(self) -> None:
        """Read the key."""
        key = settings.VIRUSTOTAL_API_KEY
        self._client = VirusTotal(key) if key else None

    def problem(self, checksum: str) -> str:
        """Say why a file has to be refused.

        Args:
            checksum: Its SHA-256.

        Returns:
            The reason, or an empty string.
        """
        detections = self._client.detections(checksum) if self._client else 0
        return f"{detections} antivirus programs of VirusTotal flag it." if detections else ""


def find_problem(edition: Edition, file_format: str, report: Report, checksum: str, antivirus: Antivirus) -> str:
    """Put together everything that is known about a file.

    Args:
        edition: The edition it should be.
        file_format: The format it should have.
        report: What the inspection says.
        checksum: Its SHA-256.
        antivirus: Asked last, and only about files with nothing wrong.

    Returns:
        Why it has to be refused, or an empty string.
    """
    return report.problem or other_book(edition, file_format, report) or antivirus.problem(checksum)


def other_book(edition: Edition, file_format: str, report: Report) -> str:
    """Compare what a file says of itself with the record of its source.

    The title proves nothing: sources shorten it in one place and not in the
    other.

    Args:
        edition: The edition.
        file_format: The format of the file.
        report: What the inspection read.

    Returns:
        What does not match, or an empty string. Nothing is compared when the
        edition was written by hand, or the metadata of the format are not read.
    """
    if not edition.source_record or file_format != FileFormat.EPUB:
        return ""
    if edition.source_identifier not in {text.rpartition("/")[2] for text in report.identifiers}:
        return "The file says it is another book."
    # The catalog has the language of the record; a file may add the country, as in en-GB.
    if edition.source_record.get("language") not in {text.lower().partition("-")[0] for text in report.languages}:
        return "The file says it is in another language."
    return ""


def checksum_of(path: Path) -> str:
    """Return the SHA-256 of a file.

    Args:
        path: The file.

    Returns:
        The sum, in hexadecimal.
    """
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def take_out(file: File, folder: Path) -> Path | None:
    """Copy a file of the storage into the quarantine.

    Args:
        file: The file.
        folder: The quarantine.

    Returns:
        The copy, or None when the storage does not have it.
    """
    path = folder / str(file.pk)
    try:
        with file.content.open("rb") as content, path.open("wb") as copy:
            shutil.copyfileobj(content, copy)
    except FileNotFoundError:
        return None
    return path


def store(edition: Edition, path: Path, checksum: str) -> None:
    """Save the EPUB of an edition in our storage.

    Args:
        edition: The edition.
        path: The file, already checked.
        checksum: Its SHA-256.
    """
    with path.open("rb") as content:
        File.objects.create(
            edition=edition,
            format=FileFormat.EPUB,
            content=DjangoFile(content, name=path.name),
            size=path.stat().st_size,
            checksum=checksum,
            inspected_at=timezone.now(),
        )


def note(edition: Edition, problem: str) -> None:
    """Write down that the file of an edition was asked for.

    Args:
        edition: The edition.
        problem: Why there is no file; empty when there is one.
    """
    Edition.objects.filter(pk=edition.pk).update(files_checked_at=timezone.now(), file_problem=problem)
