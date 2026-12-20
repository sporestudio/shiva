"""Inspects files, each in a process of its own.

As a program, ``python -m inspector.service <jobs> <reports>``, it waits for
one batch, inspects it and ends: Docker then starts it clean for the next.
The only way in is a folder it cannot write, and the only way out, another.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

CHECK = Path(__file__).with_name("check.py")
FILE_SECONDS = 120
POLL_SECONDS = 0.2
MAX_TEXT = 200
# Written last in the folder of a batch: which files it has, and their formats.
MANIFEST = "ready.json"


@dataclass(frozen=True)
class Report:
    """What the inspection of a file says.

    Attributes:
        problem: Why it has to be refused; empty when nothing is wrong.
        identifiers: The identifiers that the file gives itself.
        languages: The languages it says it is written in.
    """

    problem: str = ""
    identifiers: tuple[str, ...] = ()
    languages: tuple[str, ...] = ()


UNFINISHED = Report("The inspection did not finish.")


def read_report(data: object) -> Report:
    """Read a report that comes from a process that opened the file.

    Args:
        data: What it wrote, which the file could have changed.

    Returns:
        The report; one that refuses the file when it has another shape.
    """
    if not isinstance(data, dict) or not isinstance(data.get("problem"), str):
        return UNFINISHED
    if data["problem"]:
        return Report("".join(filter(str.isprintable, data["problem"]))[:MAX_TEXT])
    lists = [data.get("identifiers"), data.get("languages")]
    if not all(isinstance(values, list) and all(isinstance(value, str) for value in values) for values in lists):
        return UNFINISHED
    [identifiers, languages] = (tuple(value[:MAX_TEXT] for value in values or ()) for values in lists)
    return Report(identifiers=identifiers, languages=languages)


def inspect_file(path: Path, file_format: str) -> Report:
    """Inspect a file in a process that knows nothing.

    Args:
        path: The file.
        file_format: What it should be, such as ``epub``.

    Returns:
        The report. A process that breaks refuses the file.
    """
    command = [sys.executable, "-I", str(CHECK), str(path), file_format]
    try:
        result = subprocess.run(  # noqa: S603 - our own program; the file is only an argument
            command, capture_output=True, check=True, timeout=FILE_SECONDS, cwd="/", env={}
        )
        return read_report(json.loads(result.stdout))
    except (subprocess.SubprocessError, ValueError):
        return UNFINISHED


def serve(jobs: Path, reports: Path) -> None:
    """Wait for a batch and inspect it.

    Args:
        jobs: Where the batches appear, a folder for each.
        reports: Where to write the reports, a file for each batch.
    """
    while True:
        for manifest in sorted(jobs.glob(f"*/{MANIFEST}")):
            job = manifest.parent
            report = reports / f"{job.name}.json"
            if report.exists():
                continue
            files = json.loads(manifest.read_text(encoding="utf-8"))
            found = {key: asdict(inspect_file(job / name, kind)) for key, [name, kind] in files.items()}
            write_whole(report, found)
            return
        time.sleep(POLL_SECONDS)


def write_whole(path: Path, data: object) -> None:
    """Write a file of JSON that nobody can see half written.

    Args:
        path: The file.
        data: What to write.
    """
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data), encoding="utf-8")
    part.rename(path)


if __name__ == "__main__":
    serve(*map(Path, sys.argv[1:]))
