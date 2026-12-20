"""Where files wait until they are known to be good.

With ``INSPECTOR_FOLDER``, the files are opened in another container, which has
no network and no secrets (``inspector.service``). Without it, in development,
they are opened in a process of this computer.
"""

from __future__ import annotations

import json
import shutil
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from django.conf import settings

from ingest.records import SourceError
from inspector.service import MANIFEST, POLL_SECONDS, UNFINISHED, Report, inspect_file, read_report, write_whole

if TYPE_CHECKING:
    from collections.abc import Iterator

WAIT_SECONDS = 20 * 60
MAX_REPORT = 1024**2
ABANDONED_SECONDS = 24 * 60 * 60


class InspectorError(SourceError):
    """The container that opens the files does not answer."""


@contextmanager
def quarantine() -> Iterator[Path]:
    """Give a folder for files that nobody has checked.

    Yields:
        The folder, which disappears at the end with everything in it.
    """
    jobs = None
    if settings.INSPECTOR_FOLDER:
        jobs = Path(settings.INSPECTOR_FOLDER) / "jobs"
        remove_abandoned(Path(settings.INSPECTOR_FOLDER))
    with TemporaryDirectory(prefix="shiva-", dir=jobs) as folder:
        yield Path(folder)


def remove_abandoned(folder: Path) -> None:
    """Delete what a process left behind when it was killed.

    Args:
        folder: The one shared with the inspector.
    """
    limit = time.time() - ABANDONED_SECONDS
    for path in [*folder.glob("jobs/*"), *folder.glob("reports/*")]:
        if path.stat().st_mtime < limit:
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)


def inspect(folder: Path, files: dict[str, tuple[Path, str]]) -> dict[str, Report]:
    """Inspect files of the quarantine.

    Args:
        folder: The one that ``quarantine`` gave.
        files: The files, with their formats, by any name.

    Returns:
        A report for each file, by the same name.

    Raises:
        InspectorError: The inspector does not answer.
    """
    if not files:
        return {}
    if not settings.INSPECTOR_FOLDER:
        return {key: inspect_file(path, kind) for key, (path, kind) in files.items()}
    manifest = folder / MANIFEST
    answer = Path(settings.INSPECTOR_FOLDER) / "reports" / f"{folder.name}.json"
    write_whole(manifest, {key: (str(path.relative_to(folder)), kind) for key, (path, kind) in files.items()})
    try:
        deadline = time.monotonic() + WAIT_SECONDS
        while not answer.exists():
            if time.monotonic() > deadline:
                msg = "The inspector does not answer: is its container running?"
                raise InspectorError(msg)
            time.sleep(POLL_SECONDS)
        with answer.open("rb") as file:
            content = file.read(MAX_REPORT)
    finally:
        manifest.unlink()  # first, or the inspector would take the batch again
        answer.unlink(missing_ok=True)
    try:
        data = json.loads(content)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return dict.fromkeys(files, UNFINISHED)
    return {key: read_report(data.get(key)) for key in files}
