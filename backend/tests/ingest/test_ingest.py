"""Tests of the nightly run, from the mirror to what a reader can download."""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.utils import timezone

from catalog.models import Author, Contributor, Edition, File, RightsStatus, Work
from catalog.sample import load_sample, remove_sample
from catalog.services import refresh_outdated_rights
from ingest import gutenberg, services
from ingest.loader import load_catalog
from ingest.records import SourceError
from ingest.tasks import ingest_gutenberg
from tests.ingest.mirror import AUSTEN, Mirror, epub, rdf

if TYPE_CHECKING:
    from pathlib import Path

    from django.test import Client

pytestmark = pytest.mark.django_db

RUSSELL = ("9", "Russell, Bertrand", 1872, 1970)


@pytest.fixture
def mirror(monkeypatch: pytest.MonkeyPatch) -> Mirror:
    """Replace the network with a mirror that has one book."""
    fake = Mirror({158: rdf(158)}, {158: epub()})
    monkeypatch.setattr("ingest.gutenberg.subprocess.run", fake.run)
    return fake


def run(files: int = 10) -> dict[str, int]:
    """Run the ingest."""
    return services.ingest_gutenberg(files)


def book(client: Client, title: str) -> dict[str, Any]:
    """Return a book as a reader in Spain sees it."""
    result: dict[str, Any] = client.get(f"/api/books/{Work.objects.get(title=title).pk}").json()
    return result


def test_a_free_book_can_be_found_and_downloaded(client: Client, mirror: Mirror) -> None:
    """The whole way, without touching the website of the source."""
    totals = run()

    assert (totals["created"], totals["files copied"]) == (1, 1)
    assert mirror.asked == ["feeds/rdf-files.tar.bz2", "158/pg158.epub"]
    [found] = client.get("/api/books", {"q": "emma austen"}).json()["items"]
    assert (found["title"], found["authors"], found["availability"]) == ("Emma", ["Jane Austen"], "free")
    [edition] = book(client, "Emma")["editions"]
    assert edition["source"] == {"name": "Project Gutenberg", "url": "https://www.gutenberg.org/ebooks/158"}
    response = client.get(edition["files"][0]["download_url"])
    assert b"".join(response.streaming_content) == epub()  # type: ignore[attr-defined]  # a streaming response


@pytest.mark.usefixtures("mirror")
def test_a_second_run_changes_nothing() -> None:
    """The task can be repeated without duplicating records."""
    run()
    totals = run()

    assert (totals["created"], totals["updated"], totals["unchanged"], totals["files copied"]) == (0, 0, 1, 0)
    assert (Work.objects.count(), Author.objects.count(), File.objects.count()) == (1, 1, 1)


def test_only_free_books_are_copied(client: Client, mirror: Mirror) -> None:
    """A protected book is listed, and its file is never asked for."""
    mirror.records[1] = rdf(1, "Why Men Fight", authors=[RUSSELL])
    mirror.records[2] = rdf(2, "Of Unknown Origin", classes=["DA"])
    mirror.books |= {1: epub(), 2: epub()}

    run()

    assert File.objects.count() == 1
    assert mirror.asked[1:] == ["158/pg158.epub"]
    assert book(client, "Why Men Fight")["availability"] == "copyrighted"
    assert book(client, "Of Unknown Origin")["availability"] == "unknown"


def test_the_most_read_books_are_copied_first(mirror: Mirror) -> None:
    """Every night copies a few, so the order matters."""
    mirror.records[1] = rdf(1, "Persuasion", downloads=99)
    mirror.books[1] = epub()

    run(files=1)

    assert File.objects.get().edition.title == "Persuasion"


def test_editions_of_a_book_are_one_work(mirror: Mirror) -> None:
    """The same title by the same author; another author is another book."""
    mirror.records[2] = rdf(2, "EMMA")
    mirror.records[3] = rdf(3, "Emma", authors=[RUSSELL])
    mirror.records[4] = rdf(4, "Emma", authors=[AUSTEN, RUSSELL])
    mirror.records[5] = rdf(5, "Emma", authors=[])

    run()

    assert sorted(work.editions.count() for work in Work.objects.all()) == [1, 1, 1, 2]


def test_a_correction_made_here_survives_until_the_source_changes(mirror: Mirror) -> None:
    """An admin found a later death: the next night must not free the book again."""
    run()
    Author.objects.update(death_year=1990)

    mirror.records[2] = rdf(2, "Persuasion")
    run()
    assert Author.objects.get().death_year == 1990
    assert set(RightsStatus.objects.filter(edition__title="Persuasion").values_list("status", flat=True)) == {
        "copyrighted"
    }

    mirror.records[158] = rdf(158, authors=[("68", "Austen, Jane", 1775, 1800)])
    run()
    assert Author.objects.get().death_year == 1800


def test_years_corrected_on_both_sides_can_disagree(mirror: Mirror) -> None:
    """The run goes on, and the death keeps deciding."""
    run()
    Author.objects.update(birth_year=1600, death_year=1700)

    mirror.records[158] = rdf(158, authors=[("68", "Austen, Jane", 1776, 1817)])
    run()

    assert (Author.objects.get().birth_year, Author.objects.get().death_year) == (None, 1700)


def test_a_change_in_the_source_is_applied(mirror: Mirror) -> None:
    """A translator added later closes the download."""
    run()
    mirror.records[158] = rdf(158, "Emma, a Novel", others=[("trl", RUSSELL)], authors=[AUSTEN, RUSSELL])

    totals = run()

    assert totals["updated"] == 1
    work = Work.objects.get()
    assert (work.title, work.original_language, work.authors.count()) == ("Emma, a Novel", "", 2)
    assert Contributor.objects.get().name == "Bertrand Russell"
    assert RightsStatus.objects.get().status == "copyrighted"


def test_authors_are_added_when_the_work_has_other_editions(mirror: Mirror) -> None:
    """One record cannot take an author away from the others."""
    mirror.records[2] = rdf(2)
    run()
    mirror.records[2] = rdf(2, authors=[RUSSELL])

    run()

    assert Work.objects.get().authors.count() == 2


def test_a_book_withdrawn_by_the_source_disappears(client: Client, mirror: Mirror) -> None:
    """It may be because of its rights, and it stays hidden if it comes back."""
    mirror.records[2] = rdf(2, "Persuasion")
    run()
    gone = mirror.records.pop(158)

    assert run()["hidden"] == 1
    assert client.get("/api/books", {"q": "emma"}).json()["total"] == 0

    mirror.records[158] = gone
    assert run()["hidden"] == 0
    assert client.get("/api/books", {"q": "emma"}).json()["total"] == 0


def test_a_catalog_cut_short_hides_nothing(mirror: Mirror, monkeypatch: pytest.MonkeyPatch) -> None:
    """Losing most books in a night is an error, not a withdrawal."""
    monkeypatch.setattr("ingest.loader.SMALL_LOSS", 0)
    mirror.records[2] = rdf(2, "Persuasion")
    run()
    del mirror.records[158]

    with pytest.raises(CommandError, match="nothing was hidden"):
        call_command("ingest_gutenberg")

    assert not Edition.objects.exclude(hidden_at=None).exists()


@pytest.mark.parametrize("content", [None, b"<html>Not found</html>", epub()[:-30], epub().replace(b"truth", b"trust")])
def test_a_missing_or_broken_file_is_not_offered(mirror: Mirror, content: bytes | None) -> None:
    """It is asked for again after a month, not every night."""
    mirror.books = {} if content is None else {158: content}

    run()
    run()
    assert not File.objects.exists()
    assert mirror.asked.count("158/pg158.epub") == 1

    mirror.books = {158: epub()}
    Edition.objects.update(files_checked_at=timezone.now() - timedelta(days=31))
    run()
    assert File.objects.exists()


def test_a_takedown_is_never_undone(client: Client, mirror: Mirror) -> None:
    """Neither the file nor a new edition of a hidden book come back."""
    run()
    File.objects.update(hidden_at=timezone.now())
    run()
    assert book(client, "Emma")["formats"] == []

    Work.objects.update(hidden_at=timezone.now())
    mirror.records[2] = rdf(2)
    run()
    assert client.get("/api/books", {"q": "emma"}).json()["total"] == 0


def test_the_rights_are_computed_again_every_year(mirror: Mirror) -> None:
    """An author who died in 1946 is free in Spain from 2027."""
    mirror.records = {1: rdf(1, authors=[("1", "Somebody", 1880, 1946)])}
    books = filter(None, map(gutenberg.read_book, mirror.records.values()))
    load_catalog(gutenberg.source(), books, date(2026, 12, 31))
    assert RightsStatus.objects.get().status == "copyrighted"

    assert refresh_outdated_rights(date(2026, 12, 31)) == 0
    assert refresh_outdated_rights(date(2027, 1, 1)) == 1

    assert RightsStatus.objects.get().status == "free"


def test_a_mirror_that_does_not_answer_is_an_error(mirror: Mirror, monkeypatch: pytest.MonkeyPatch) -> None:
    """The command says why."""
    mirror.code = 30
    with pytest.raises(CommandError, match="code 30: rsync error: timeout"):
        call_command("ingest_gutenberg")

    def missing(*_args: object, **_options: object) -> None:
        raise FileNotFoundError

    monkeypatch.setattr("ingest.gutenberg.subprocess.run", missing)
    with pytest.raises(CommandError, match="did not finish"):
        call_command("ingest_gutenberg")


def test_a_mirror_without_the_catalog_is_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty answer must not be read as an empty catalog."""
    monkeypatch.setattr(gutenberg, "copy_from_mirror", lambda *_args, **_options: None)

    with pytest.raises(SourceError, match="does not have"):
        gutenberg.fetch_catalog(tmp_path)


@pytest.mark.usefixtures("mirror")
def test_two_runs_never_overlap() -> None:
    """The second one leaves without an error."""
    other = connection.copy()
    try:
        with other.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s)", [services.GUTENBERG_LOCK])
            assert ingest_gutenberg() == {}
    finally:
        other.close()

    assert ingest_gutenberg()["created"] == 1


def test_the_sample_gives_way_to_the_real_books(mirror: Mirror) -> None:
    """Removing it keeps the works that a source also has."""
    load_sample(date(2026, 12, 19))
    run()
    emma = Work.objects.get(title="Emma")
    assert emma.editions.count() == 2

    call_command("seed_catalog", "--remove", verbosity=0)

    assert list(Work.objects.all()) == [emma]
    assert emma.editions.get().source.slug == "project-gutenberg"
    assert remove_sample() == 0
    assert mirror.asked
