"""Tests of the way into the storage, and of the files that are already there."""

from __future__ import annotations

import json
import os
from email.message import Message
from io import BytesIO
from pathlib import Path
from threading import Thread
from typing import TYPE_CHECKING
from urllib.error import HTTPError, URLError

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from catalog.models import Edition, File
from catalog.sample import load_sample
from ingest import quarantine, services, virustotal
from ingest.quarantine import InspectorError, inspect
from ingest.tasks import recheck_files
from inspector.service import UNFINISHED, serve
from tests.ingest.mirror import Mirror, epub, rdf

if TYPE_CHECKING:
    from urllib.request import Request

    from django.test import Client
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

ANONYMOUS = "<package><spine><itemref/></spine></package>"


@pytest.fixture(autouse=True)
def mirror(monkeypatch: pytest.MonkeyPatch) -> Mirror:
    """Replace the network with a mirror that has one book."""
    fake = Mirror({158: rdf(158)}, {158: epub()})
    monkeypatch.setattr("ingest.gutenberg.subprocess.run", fake.run)
    return fake


@pytest.fixture
def shared(tmp_path: Path, settings: Settings) -> Path:
    """Share a folder with an inspector, as the containers do."""
    folder = tmp_path / "quarantine"  # the books of the tests are in tmp_path
    for name in ("jobs", "reports"):
        (folder / name).mkdir(parents=True)
    settings.INSPECTOR_FOLDER = str(folder)
    return folder


class Answers:
    """VirusTotal, as the tests want it."""

    def __init__(self) -> None:
        """Start with a file that nobody flags."""
        self.asked: list[str] = []
        self.answer: object = {"malicious": 0, "suspicious": 0, "undetected": 60}

    def open(self, request: Request, **_options: object) -> BytesIO:
        """Answer like urlopen."""
        assert request.get_header("X-apikey") == "a-key"
        assert request.get_header("User-agent") == "shiva"
        self.asked.append(request.full_url.rpartition("/")[2])
        if isinstance(self.answer, int):
            raise HTTPError(request.full_url, self.answer, "", Message(), BytesIO())
        if isinstance(self.answer, Exception):
            raise self.answer
        return BytesIO(json.dumps({"data": {"attributes": {"last_analysis_stats": self.answer}}}).encode())


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> Answers:
    """Turn VirusTotal on, without its network and its pauses."""
    fake = Answers()
    settings.VIRUSTOTAL_API_KEY = "a-key"
    monkeypatch.setattr(virustotal, "urlopen", fake.open)
    monkeypatch.setattr(virustotal, "SECONDS_BETWEEN", 0)
    return fake


def run() -> int:
    """Run the ingest, and return how many files it stored."""
    return services.ingest_gutenberg(10)["files copied"]


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        (epub(number=159), "The file says it is another book."),
        (epub(number=1158), "The file says it is another book."),
        (epub(language="fr"), "The file says it is in another language."),
        (epub(files={"book.opf": ANONYMOUS}), "The file says it is another book."),
        (epub(files={"setup.exe": b"MZ"}), "setup.exe is not a text, a picture or a font."),
    ],
)
def test_a_refused_file_says_why(admin_client: Client, mirror: Mirror, content: bytes, problem: str) -> None:
    """Nobody can download it, and the admin site has the reason."""
    mirror.books[158] = content

    assert run() == 0

    assert not File.objects.exists()
    assert problem in admin_client.get("/admin/catalog/edition/").content.decode()


def test_the_country_of_a_language_does_not_matter(mirror: Mirror) -> None:
    """The catalog says en, and the file can say en-GB."""
    mirror.books[158] = epub(language="en-GB")

    assert run() == 1


def test_the_files_are_opened_by_the_inspector(shared: Path) -> None:
    """The process with the database only reads its reports, and leaves nothing behind."""
    inspector = Thread(target=serve, args=(shared / "jobs", shared / "reports"), daemon=True)
    inspector.start()

    assert run() == 1

    inspector.join(timeout=10)
    assert [*shared.glob("*/*")] == []


@pytest.mark.parametrize("report", ["", "[]", '{"other": {}}'])
def test_a_strange_answer_of_the_inspector_refuses_the_files(shared: Path, report: str) -> None:
    """It opens what nobody trusts, so nobody trusts it."""
    folder = shared / "jobs" / "batch"
    folder.mkdir()
    (shared / "reports" / "batch.json").write_text(report)

    assert inspect(folder, {"158": (folder / "book", "epub")}) == {"158": UNFINISHED}


def test_an_inspector_that_is_not_there_stops_the_run(shared: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nothing is stored without its inspection."""
    monkeypatch.setattr(quarantine, "WAIT_SECONDS", 0)

    with pytest.raises(InspectorError, match="is its container running"):
        run()
    assert not File.objects.exists()
    assert [*shared.glob("*/*")] == []


@pytest.mark.usefixtures("shared")
def test_what_a_dead_process_left_is_deleted(shared: Path) -> None:
    """After a day, so a batch in progress is never touched."""
    old, new = shared / "jobs" / "old", shared / "jobs" / "new"
    report = shared / "reports" / "old.json"
    old.mkdir()
    new.mkdir()
    report.touch()
    for path in (old, report):
        os.utime(path, (0, 0))

    with quarantine.quarantine():
        pass

    assert [*shared.glob("*/*")] == [new]


def test_only_the_checksum_goes_to_virustotal(answers: Answers) -> None:
    """A file that it has never seen is not a bad one."""
    answers.answer = 404

    assert run() == 1
    assert answers.asked == [File.objects.get().checksum]


def test_a_file_flagged_by_virustotal_is_refused(answers: Answers) -> None:
    """One antivirus is enough."""
    answers.answer = {"malicious": 1, "suspicious": 1}

    assert run() == 0
    assert Edition.objects.get().file_problem == "2 antivirus programs of VirusTotal flag it."


@pytest.mark.parametrize("answer", [429, 401, URLError("no network"), {"harmless": 1}])
def test_without_an_answer_the_file_waits(answers: Answers, answer: object) -> None:
    """The quota is spent every night: the rest is asked for the next one, not in a month."""
    answers.answer = answer

    assert run() == 0
    assert Edition.objects.get().files_checked_at is None

    answers.answer = {"malicious": 0, "suspicious": 0}
    assert run() == 1


def test_a_bad_file_is_not_asked_about(answers: Answers, mirror: Mirror) -> None:
    """The requests of a day are few."""
    mirror.books[158] = b"MZ"

    assert run() == 0
    assert answers.asked == []


def test_stored_files_are_checked_again(client: Client, answers: Answers) -> None:
    """Antivirus programs learn: a file that was good can stop being so."""
    run()
    file = File.objects.get()
    assert services.recheck_files(10) == {"files checked": 1, "files hidden": 0}

    answers.answer = {"malicious": 3, "suspicious": 0}
    assert recheck_files() == {"files checked": 1, "files hidden": 1}

    assert client.get(f"/api/files/{file.pk}/download").status_code == 404
    assert Edition.objects.get().file_problem == "3 antivirus programs of VirusTotal flag it."
    assert recheck_files()["files checked"] == 0


def test_a_file_shown_again_loses_its_problem_when_it_passes(answers: Answers) -> None:
    """The admin site never tells an old reason."""
    run()
    answers.answer = {"malicious": 1, "suspicious": 0}
    services.recheck_files(10)
    File.objects.update(hidden_at=None)
    answers.answer = {"malicious": 0, "suspicious": 0}

    services.recheck_files(10)

    assert not Edition.objects.get().file_problem


def test_the_recheck_goes_on_another_day_when_the_quota_is_spent(answers: Answers) -> None:
    """Nothing is hidden for lack of an answer."""
    run()
    answers.answer = 429

    assert services.recheck_files(10) == {"files checked": 0, "files hidden": 0}


@pytest.mark.parametrize(
    ("content", "problem"), [(None, "The file is not in the storage."), (b"MZ", "The file changed in the storage.")]
)
def test_a_damaged_storage_is_noticed(content: bytes | None, problem: str) -> None:
    """Before a reader does."""
    run()
    path = Path(File.objects.get().content.path)
    path.unlink()
    if content is not None:
        path.write_bytes(content)

    call_command("recheck_files")

    assert File.objects.get().hidden_at is not None
    assert Edition.objects.get().file_problem == problem


def test_the_sample_passes_its_own_checks() -> None:
    """It has no record to be compared with."""
    load_sample(timezone.localdate())

    assert services.recheck_files(100)["files hidden"] == 0


def test_two_rechecks_never_overlap(monkeypatch: pytest.MonkeyPatch) -> None:
    """The second one does nothing."""

    def busy(_files: int) -> None:
        raise services.AlreadyRunningError

    monkeypatch.setattr(services, "recheck_files", busy)
    assert recheck_files() == {}
    monkeypatch.setattr("ingest.management.commands.recheck_files.recheck_files", busy)
    with pytest.raises(CommandError):
        call_command("recheck_files")


def test_files_cannot_be_added_by_hand(admin_client: Client) -> None:
    """The only way in is through the inspection."""
    run()

    assert admin_client.get("/admin/catalog/file/add/").status_code == 403
    assert (
        'type="file"' not in admin_client.get(f"/admin/catalog/file/{File.objects.get().pk}/change/").content.decode()
    )
