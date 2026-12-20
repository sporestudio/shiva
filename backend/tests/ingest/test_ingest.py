"""Tests of the nightly run, from the mirror to what a reader can download."""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.urls import reverse
from django.utils import timezone

from catalog.models import Author, AuthorIdentity, Contributor, Edition, File, RightsStatus, Work
from catalog.sample import load_sample, remove_sample
from catalog.services import refresh_outdated_rights
from ingest import gutenberg, loader, services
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
    source = edition["source"]
    assert (source["name"], source["url"]) == ("Project Gutenberg", "https://www.gutenberg.org/ebooks/158")
    assert source["notice"].startswith("This eBook is for the use of anyone anywhere")
    assert source["terms_url"] == "https://www.gutenberg.org/policy/license.html"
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
    mirror.books |= {1: epub(number=1), 2: epub(number=2)}

    run()

    assert File.objects.count() == 1
    assert mirror.asked[1:] == ["158/pg158.epub"]
    assert book(client, "Why Men Fight")["availability"] == "copyrighted"
    assert book(client, "Of Unknown Origin")["availability"] == "unknown"


def test_the_most_read_books_are_copied_first(mirror: Mirror) -> None:
    """Every night copies a few, so the order matters."""
    mirror.records[1] = rdf(1, "Persuasion", downloads=99)
    mirror.books[1] = epub(number=1)

    run(files=1)

    assert File.objects.get().edition.title == "Persuasion"


def test_the_downloads_of_a_source_make_a_book_popular(client: Client, mirror: Mirror) -> None:
    """Every edition of a work counts, and the number follows the source."""
    mirror.records |= {2: rdf(2, downloads=7), 3: rdf(3, "Persuasion", downloads=15)}
    run()
    assert Work.objects.get(title="Emma").popularity == 17
    assert [item["title"] for item in client.get("/api/books").json()["items"]] == ["Emma", "Persuasion"]

    mirror.records[2] = rdf(2, downloads=1)
    run()
    assert [item["title"] for item in client.get("/api/books").json()["items"]] == ["Persuasion", "Emma"]


def test_editions_of_a_book_are_one_work(mirror: Mirror) -> None:
    """The same title by the same author; another author is another book."""
    mirror.records[2] = rdf(2, "EMMA")
    mirror.records[3] = rdf(3, "Emma", authors=[RUSSELL])
    mirror.records[4] = rdf(4, "Emma", authors=[AUSTEN, RUSSELL])
    mirror.records[5] = rdf(5, "Emma", authors=[])

    run()

    assert sorted(work.editions.count() for work in Work.objects.all()) == [1, 1, 1, 2]


def test_a_year_corrected_here_survives(mirror: Mirror) -> None:
    """An admin found a later death: no night may free the book again."""
    run()
    Author.objects.update(death_year=1990)

    mirror.records[2] = rdf(2, "Persuasion")
    run()
    assert Author.objects.get().death_year == 1990
    assert set(RightsStatus.objects.filter(edition__title="Persuasion").values_list("status", flat=True)) == {
        "copyrighted"
    }

    # Not even when the source changes its own year.
    mirror.records[158] = rdf(158, authors=[("68", "Austen, Jane", 1775, 1800)])
    run()
    assert Author.objects.get().death_year == 1990
    assert set(RightsStatus.objects.values_list("status", flat=True)) == {"copyrighted"}


def test_a_year_changed_by_the_source_is_applied(mirror: Mirror) -> None:
    """Every book of the author follows, also the ones that did not change."""
    mirror.records[2] = rdf(2, "Persuasion")
    run()
    mirror.records[158] = rdf(158, authors=[("68", "Austen, Jane", 1775, 1850)])
    mirror.records[2] = rdf(2, "Persuasion", authors=[("68", "Austen, Jane", 1775, 1850)])

    run()

    assert Author.objects.get().death_year == 1850


def test_years_corrected_on_both_sides_can_disagree(mirror: Mirror) -> None:
    """The run goes on, and the death keeps deciding."""
    run()
    Author.objects.update(death_year=1780)

    mirror.records[158] = rdf(158, authors=[("68", "Austen, Jane", 1790, 1850)])
    run()

    assert (Author.objects.get().birth_year, Author.objects.get().death_year) == (None, 1780)


def test_what_an_admin_added_survives_a_change(mirror: Mirror) -> None:
    """A translator, a co-author and a language taken away all close the book."""
    run()
    work, edition = Work.objects.get(), Edition.objects.get()
    Contributor.objects.create(edition=edition, name="Ana Ruiz", role="translator", death_year=1990)
    work.authors.add(Author.objects.create(name="Bertrand Russell", sort_name="Russell, Bertrand", death_year=1970))
    Work.objects.update(original_language="")

    mirror.records[158] = rdf(158, "Emma, a Novel", others=[("ill", ("7", "Doré, Gustave", 1832, 1883))])
    run()

    work.refresh_from_db()
    assert (work.title, work.original_language, work.authors.count()) == ("Emma, a Novel", "", 2)
    assert set(edition.contributors.values_list("name", flat=True)) == {"Ana Ruiz", "Gustave Doré"}
    assert edition.rights.get().status == "copyrighted"


def correct_work(admin_client: Client, **changes: Any) -> None:  # noqa: ANN401 - the fields of a form
    """Change the work in the admin site."""
    work = Work.objects.get()
    data = {
        "title": work.title,
        "sort_title": work.sort_title,
        "authors": list(work.authors.values_list("pk", flat=True)),
        "subjects": "\r\n".join(work.subjects),
        "original_language": work.original_language,
        "editions-TOTAL_FORMS": 0,
        "editions-INITIAL_FORMS": 0,
        **changes,
    }
    response = admin_client.post(reverse("admin:catalog_work_change", args=[work.pk]), data)
    assert response.status_code == 302
    assert Work.objects.get().corrected_fields == list(changes)


def test_a_language_taken_away_by_an_admin_never_comes_back(admin_client: Client, mirror: Mirror) -> None:
    """Neither with a new edition, nor when the source changes its mind about one."""
    run()
    correct_work(admin_client, original_language="")
    criticism = ["English fiction -- History and criticism"]

    for records in (
        {2: rdf(2, headings=criticism)},
        {2: rdf(2)},
        {158: rdf(158, headings=criticism), 2: rdf(2, headings=criticism)},
        {158: rdf(158), 2: rdf(2)},
    ):
        mirror.records |= records
        run()
        assert Work.objects.get().original_language == ""
        assert set(RightsStatus.objects.values_list("status", flat=True)) == {"unknown"}


@pytest.mark.parametrize("person", [("506", "Ormsby, John", 1829, 1895), ("506", "Ormsby, J.", 1829, 1895)])
@pytest.mark.parametrize("role", ["trl", "edt"])
def test_a_contributor_corrected_here_survives_a_new_name_or_role(
    mirror: Mirror, person: tuple[str, str, int, int], role: str
) -> None:
    """The year found by an admin keeps closing the book."""
    mirror.records[158] = rdf(158, others=[("trl", ("506", "Ormsby, J.", 1829, 1895))])
    run()
    Contributor.objects.update(death_year=1990)

    mirror.records[158] = rdf(158, "Emma, a Novel", others=[(role, person)])
    run()

    assert Contributor.objects.filter(death_year=1990).exists()
    assert RightsStatus.objects.get().status == "copyrighted"


def test_an_author_corrected_here_survives_a_new_identifier(admin_client: Client, mirror: Mirror) -> None:
    """The source joins two records of one person, and its year comes back with them."""
    run()
    data = {"name": "Jane Austen", "sort_name": "Austen, Jane", "birth_year": 1775, "death_year": 1990}
    author = Author.objects.get()
    assert admin_client.post(reverse("admin:catalog_author_change", args=[author.pk]), data).status_code == 302

    mirror.records[158] = rdf(158, authors=[("70", *AUSTEN[1:])])
    run()

    assert Work.objects.get().authors.count() == 2
    assert RightsStatus.objects.get().status == "copyrighted"


def test_a_year_corrected_here_survives_the_source_agreeing_for_a_while(admin_client: Client, mirror: Mirror) -> None:
    """The source says the same as the admin, and then goes back."""
    run()
    data = {"name": "Jane Austen", "sort_name": "Austen, Jane", "birth_year": 1775, "death_year": 1990}
    admin_client.post(reverse("admin:catalog_author_change", args=[Author.objects.get().pk]), data)

    for year in (1990, 1817):
        mirror.records[158] = rdf(158, authors=[("68", "Austen, Jane", 1775, year)])
        run()

    assert Author.objects.get().death_year == 1990


def test_a_work_left_without_authors_by_an_admin_stays_so(admin_client: Client, mirror: Mirror) -> None:
    """Somebody found that the author was wrong, and nobody knows the right one."""
    run()
    correct_work(admin_client, authors=[])

    mirror.records[158] = rdf(158, authors=[("70", "Austen, James", 1765, 1819)])
    run()

    assert not Work.objects.get().authors.exists()
    assert RightsStatus.objects.get().status == "unknown"


def test_a_new_number_of_a_corrected_and_hidden_book_is_hidden(admin_client: Client, mirror: Mirror) -> None:
    """It is found by what the source says, not by what an admin wrote."""
    run()
    correct_work(admin_client, title="Emma, Corrected")
    Work.objects.update(hidden_at=timezone.now())

    mirror.records[2] = rdf(2)
    run()

    assert Work.objects.get().editions.count() == 2


def test_a_field_that_old_records_did_not_have_is_filled_in(mirror: Mirror) -> None:
    """The records loaded before we looked for translations do not say."""
    mirror.records[158] = rdf(158, "Emma, from the French of Madame Dupont")
    run()
    edition = Edition.objects.get()
    del edition.source_record["may_be_translated"]
    edition.may_be_translated = False
    edition.save()

    run()

    edition.refresh_from_db()
    assert edition.may_be_translated


def test_the_number_of_hidden_books_does_not_stop_the_run(mirror: Mirror, monkeypatch: pytest.MonkeyPatch) -> None:
    """The withdrawals of years are not the loss of one night."""
    mirror.records[2] = rdf(2, "Persuasion")
    run()
    del mirror.records[158]
    run()
    monkeypatch.setattr("ingest.loader.SMALL_LOSS", 0)

    assert run()["hidden"] == 0


@pytest.mark.parametrize("numbers", [(1, 2), (2, 1)])
def test_a_translation_stays_unknown_next_to_the_original(mirror: Mirror, numbers: tuple[int, int]) -> None:
    """Whichever comes first, the original says nothing about the translator."""
    original, signed = numbers
    note = "<dcterms:description>Translated by a friend.</dcterms:description>"
    mirror.records = {number: rdf(number, more=note if number == signed else "") for number in (1, 2)}

    run()

    work = Work.objects.get()
    assert work.original_language == "en"
    status = {edition.source_identifier: edition.rights.get().status for edition in work.editions.all()}
    assert status == {str(original): "free", str(signed): "unknown"}


def test_a_takedown_made_during_the_run_is_not_undone(mirror: Mirror, monkeypatch: pytest.MonkeyPatch) -> None:
    """The books of a batch are read before they are written."""
    run()
    mirror.records[158] = rdf(158, "Emma, a Novel")
    load_record = loader.load_record

    def hide_first(*arguments: Any) -> Edition:  # noqa: ANN401 - passed on as they come
        for model in (Work, Edition):
            model.objects.update(hidden_at=timezone.now())
        return load_record(*arguments)

    monkeypatch.setattr(loader, "load_record", hide_first)
    run()

    work = Work.objects.get()
    assert work.title == "Emma, a Novel"
    assert work.hidden_at is not None
    assert work.editions.get().hidden_at is not None


def test_an_author_nobody_describes_keeps_the_book_closed(mirror: Mirror) -> None:
    """They are somebody, but not the same somebody in every book."""
    unknown = '<dcterms:creator rdf:resource="2009/agents/999"/>'
    mirror.records = {number: rdf(number, f"Book {number}", more=unknown) for number in (1, 2)}
    run()
    mirror.records[1] = rdf(1, "Book One", more=unknown)
    run()

    assert Author.objects.filter(name="Unnamed").count() == 2
    assert not AuthorIdentity.objects.filter(identifier="").exists()
    assert set(RightsStatus.objects.values_list("status", flat=True)) == {"unknown"}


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


def test_people_corrected_by_the_source_are_applied(mirror: Mirror) -> None:
    """A translator with another year, one taken away, and another author."""
    mirror.records[158] = rdf(158, others=[("trl", RUSSELL), ("ill", ("7", "Doré, Gustave", 1832, 1883))])
    run()
    mirror.records[158] = rdf(
        158, authors=[("70", "Austen, James", 1765, 1819)], others=[("trl", ("9", "Russell, Bertrand", 1872, 1971))]
    )

    run()

    assert list(Contributor.objects.values_list("name", "death_year")) == [("Bertrand Russell", 1971)]
    assert [author.name for author in Work.objects.get().authors.all()] == ["James Austen"]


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


def test_a_hidden_edition_hides_its_next_copies(mirror: Mirror) -> None:
    """The same text with another number; another language is another text."""
    run()
    Edition.objects.update(hidden_at=timezone.now())
    mirror.records |= {2: rdf(2), 3: rdf(3, languages=["fr"])}

    run()

    assert [edition.source_identifier for edition in Edition.objects.filter(hidden_at=None)] == ["3"]


def test_a_hidden_edition_is_found_among_works_with_the_same_title(mirror: Mirror) -> None:
    """Two works can end up with one title, and the takedown may be in the second."""
    mirror.records[2] = rdf(2, "Emma, Again")
    run()
    Work.objects.update(title="Emma")
    Edition.objects.filter(source_identifier="2").update(hidden_at=timezone.now())

    mirror.records[3] = rdf(3)
    run()

    assert Edition.objects.get(source_identifier="3").hidden_at is not None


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
