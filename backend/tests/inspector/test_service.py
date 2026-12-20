"""Tests of the program around the checks: its processes and its folders."""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING, Any

import pytest

from inspector import service
from inspector.service import UNFINISHED, Report, inspect_file, read_report, serve
from tests.ingest.mirror import epub

if TYPE_CHECKING:
    from pathlib import Path


def test_a_file_is_inspected_in_another_process(tmp_path: Path) -> None:
    """The process prints the report and nothing else."""
    good, bad = tmp_path / "good", tmp_path / "bad"
    good.write_bytes(epub())
    bad.write_bytes(b"MZ")

    assert inspect_file(good, "epub") == Report("", ("http://www.gutenberg.org/158",), ("en",))
    assert inspect_file(bad, "epub") == Report("It is not an EPUB.")


def test_a_process_that_breaks_refuses_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A file that kills or stops its process is not a good one."""
    assert inspect_file(tmp_path / "missing", "epub") == UNFINISHED

    def stuck(command: list[str], **_options: Any) -> None:  # noqa: ANN401 - as subprocess.run
        raise subprocess.TimeoutExpired(command, 1)

    monkeypatch.setattr("inspector.service.subprocess.run", stuck)
    assert inspect_file(tmp_path, "epub") == UNFINISHED


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        {},
        {"problem": 1},
        {"problem": ""},
        {"problem": "", "identifiers": "158", "languages": []},
        {"problem": "", "identifiers": [158], "languages": []},
    ],
)
def test_a_strange_report_refuses_the_file(data: object) -> None:
    """The process that opened the file could be under its control."""
    assert read_report(data) == UNFINISHED


def test_a_reason_is_short_and_printable() -> None:
    """It ends in the admin site and in the logs."""
    assert read_report({"problem": "a\n\x1b" + "b" * 500}).problem == "a" + "b" * 199


def test_one_batch_is_served_and_the_program_ends(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Docker starts it again, with nothing left of the batch."""
    jobs, reports = tmp_path / "jobs", tmp_path / "reports"
    reports.mkdir()
    for name in ("done", "next"):
        (jobs / name).mkdir(parents=True)
        (jobs / name / "book").write_bytes(epub())
    (reports / "done.json").write_text("{}")
    (jobs / "done" / service.MANIFEST).write_text(json.dumps({"1": ["book", "epub"]}))

    def arrive(_seconds: float) -> None:
        (jobs / "next" / service.MANIFEST).write_text(json.dumps({"1": ["book", "epub"]}))

    monkeypatch.setattr("inspector.service.time.sleep", arrive)
    serve(jobs, reports)

    assert json.loads((reports / "done.json").read_text()) == {}
    assert json.loads((reports / "next.json").read_text())["1"]["languages"] == ["en"]
