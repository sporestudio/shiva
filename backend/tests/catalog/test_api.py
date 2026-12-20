"""Tests of the catalog API: search, book pages and downloads."""

from __future__ import annotations

from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from django.utils import timezone

from catalog.models import Contributor, File, Rights, Work
from tests.catalog.factories import make_author, make_edition

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django import DjangoAssertNumQueries
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

FREE = {"ES": Rights.FREE}
COPYRIGHTED = {"ES": Rights.COPYRIGHTED}


def search(client: Client, **params: str | int) -> dict[str, Any]:
    """Run a search and return its JSON."""
    response = client.get("/api/books", params)
    assert response.status_code == 200, response.content
    result: dict[str, Any] = response.json()
    return result


def titles(client: Client, **params: str | int) -> list[str]:
    """Run a search and return the titles in order."""
    return [item["title"] for item in search(client, **params)["items"]]


@pytest.fixture
def shelf() -> None:
    """Create a small catalog with free and protected books."""
    sense = make_edition("Sense and Sensibility", formats=["epub", "pdf"])
    make_edition("Raison et Sensibilité", work=sense.work, language="fr")
    make_edition("Emma")
    make_edition("Jane Austen: A Life", author=make_author("Claire Tomalin", None), rights=COPYRIGHTED)
    make_edition("Jane Eyre", author=make_author("Charlotte Brontë", 1855), formats=["pdf"])


@pytest.mark.usefixtures("shelf")
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("emma", {"Emma"}),
        ("AUSTEN", {"Emma", "Jane Austen: A Life", "Sense and Sensibility"}),
        ("bronte", {"Jane Eyre"}),
        ("raison sensibilite", {"Sense and Sensibility"}),
        ("austen life", {"Jane Austen: A Life"}),
        ("Austin", {"Emma", "Jane Austen: A Life", "Sense and Sensibility"}),
        ("sense and sensibilty", {"Sense and Sensibility"}),
        ("cervantes", set()),
        ("?!", {"Emma", "Jane Austen: A Life", "Jane Eyre", "Sense and Sensibility"}),
    ],
)
def test_search_finds_titles_and_authors_despite_typos(client: Client, query: str, expected: set[str]) -> None:
    """Accents, case and small typos do not matter; noise stays out."""
    assert set(titles(client, q=query)) == expected


@pytest.mark.usefixtures("shelf")
@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"availability": "free"}, ["Emma", "Jane Eyre", "Sense and Sensibility"]),
        ({"availability": "copyrighted"}, ["Jane Austen: A Life"]),
        ({"format": "pdf"}, ["Jane Eyre", "Sense and Sensibility"]),
        ({"language": "fr"}, ["Sense and Sensibility"]),
        ({"language": "fr", "format": "pdf"}, []),
        ({"q": "austen", "availability": "free", "format": "pdf"}, ["Sense and Sensibility"]),
    ],
)
def test_filters_combine(client: Client, filters: dict[str, str], expected: list[str]) -> None:
    """The language and the format have to be met by the same edition."""
    assert titles(client, **filters) == expected


@pytest.mark.usefixtures("shelf")
def test_search_returns_one_record_per_work_with_totals(client: Client) -> None:
    """Editions are grouped, and the totals cover the whole search."""
    result = search(client, q="austen")

    assert (result["total"], result["free_total"], result["pages"]) == (3, 2, 1)
    assert result["languages"] == ["en", "fr"]
    sense = next(item for item in result["items"] if item["title"] == "Sense and Sensibility")
    assert sense["languages"] == ["en", "fr"]
    assert sense["formats"] == ["epub", "pdf"]
    assert sense["availability"] == "free"
    assert sense["licence"] == ""
    assert sense["authors"] == ["Jane Austen"]


def test_the_best_matches_come_first(client: Client) -> None:
    """The title typed, then its whole words, then the most read, and only then by name."""
    for title, popularity in [("A Dilemma", 900), ("Emma Goldman", 50), ("Emma", 1), ("Aunt Emma", 5), ("An Emma", 5)]:
        work = make_edition(title).work
        work.popularity = popularity
        work.save()

    assert titles(client, q=" emma ") == ["Emma", "Emma Goldman", "An Emma", "Aunt Emma", "A Dilemma"]
    assert titles(client)[:2] == ["A Dilemma", "Emma Goldman"]
    # With a typo, the closest ones.
    assert titles(client, q="emma goldmann")[0] == "Emma Goldman"


def test_results_are_paginated(client: Client) -> None:
    """Twenty books per page, with no book lost or repeated."""
    for number in range(23):
        make_edition(f"Book {number:02}")

    first, second = search(client), search(client, page=2)

    assert (len(first["items"]), len(second["items"]), first["pages"]) == (20, 3, 2)
    assert len({item["id"] for item in first["items"] + second["items"]}) == 23


@pytest.mark.parametrize(
    "params", [{"page": 0}, {"format": "exe"}, {"availability": "unknown"}, {"language": "English"}, {"q": "a" * 201}]
)
def test_invalid_filters_are_rejected(client: Client, params: dict[str, str | int]) -> None:
    """Bad input is the caller's error, not an empty result."""
    assert client.get("/api/books", params).status_code == 422


def test_the_queries_of_a_search_do_not_grow_with_the_results(
    client: Client, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    """A page of results takes a fixed number of queries."""
    for number in range(8):
        make_edition(f"Book {number}", formats=["epub", "pdf"])

    with django_assert_num_queries(9):
        search(client)


def test_featured_books_are_free_for_the_visitor(client: Client) -> None:
    """The home page never offers a book that cannot be downloaded."""
    for title, rights in (("Emma", FREE), ("Protected", COPYRIGHTED), ("Not chosen", FREE)):
        make_edition(title, rights=rights)
    Work.objects.exclude(title="Not chosen").update(is_featured=True)

    assert [item["title"] for item in client.get("/api/books/featured").json()] == ["Emma"]


def test_a_free_book_explains_why_and_offers_its_files(client: Client) -> None:
    """The page of a book has the reason, the source and the downloads."""
    edition = make_edition("Emma", formats=["pdf", "epub"])
    make_edition("Persuasion")
    original = edition.files.get(format="epub")
    edition.files.filter(format="pdf").update(converted_from=original)
    Contributor.objects.create(edition=edition, name="Ana Ruiz", role="illustrator")

    book = client.get(f"/api/books/{edition.work.pk}").json()

    assert book["availability"] == "free"
    assert [related["title"] for related in book["related"]] == ["Persuasion"]
    [shown] = book["editions"]
    assert shown["rights"] == "free"
    assert shown["reason"] == "For the tests."
    assert shown["source"] == {
        "name": "Test Source",
        "url": "https://example.org",
        "notice": "",
        "terms_url": "https://example.org/terms",
    }
    assert shown["contributors"] == [{"name": "Ana Ruiz", "role": "illustrator"}]
    assert [(file["format"], file["converted_from"]) for file in shown["files"]] == [("epub", None), ("pdf", "epub")]
    assert shown["files"][0]["download_url"] == f"/api/files/{original.pk}/download"


@pytest.mark.parametrize("status", [Rights.COPYRIGHTED, Rights.UNKNOWN, None])
def test_only_free_editions_are_downloadable(client: Client, status: Rights | None) -> None:
    """Protected, unknown and never assessed editions offer nothing."""
    edition = make_edition(rights={"ES": status} if status else {})

    book = client.get(f"/api/books/{edition.work.pk}").json()

    assert book["availability"] == (status or "unknown")
    assert book["formats"] == []
    assert book["editions"][0]["files"] == []
    assert client.get(f"/api/files/{edition.files.get().pk}/download").status_code == 404


def test_a_free_file_is_sent_as_an_attachment(client: Client) -> None:
    """The download has a readable name and no shared cache stores it."""
    edition = make_edition("Emma")

    response = client.get(f"/api/files/{edition.files.get().pk}/download")

    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"book"  # type: ignore[attr-defined]  # a streaming response
    assert response["Content-Disposition"] == 'attachment; filename="Emma.epub"'
    assert response["Cache-Control"] == "private, no-store"
    response.close()


@pytest.mark.parametrize("hidden", ["work", "edition", "file", "original"])
def test_takedowns_apply_at_once(client: Client, hidden: str) -> None:
    """A hidden item reaches neither the search nor the downloads."""
    edition = make_edition("Emma", formats=["epub"])
    file = edition.files.get()
    original = File.objects.create(edition=edition, format="pdf", content="x.pdf", size=1, checksum="1" * 64)
    File.objects.filter(pk=file.pk).update(converted_from=original)
    item = {"work": edition.work, "edition": edition, "file": file, "original": original}[hidden]

    item.hidden_at = timezone.now()
    item.save()

    assert client.get(f"/api/files/{file.pk}/download").status_code == 404
    whole_book = hidden in {"work", "edition"}
    assert titles(client, q="emma") == ([] if whole_book else ["Emma"])
    assert client.get(f"/api/books/{edition.work.pk}").status_code == (404 if whole_book else 200)
    assert "epub" not in {value for item in search(client)["items"] for value in item["formats"]}
    assert search(client)["languages"] == ([] if whole_book else ["en"])


@pytest.mark.parametrize(
    ("header", "free"), [("ES", True), ("es", True), ("FR", False), ("", False), ("Spain", False), (None, False)]
)
def test_the_country_header_decides_what_is_free(
    client: Client, settings: Settings, header: str | None, *, free: bool
) -> None:
    """With a header configured, the default country never applies."""
    settings.COUNTRY_HEADER = "X-Country"
    settings.DEFAULT_COUNTRY = "ES"
    edition = make_edition("Emma")
    headers = {} if header is None else {"X-Country": header}

    response = client.get(f"/api/books/{edition.work.pk}", headers=headers)
    book = response.json()
    download = client.get(f"/api/files/{edition.files.get().pk}/download", headers=headers)
    download.close()  # not read here, so the file would stay open

    assert "no-store" in response["Cache-Control"]
    assert (book["availability"] == "free") is free
    assert download.status_code == (200 if free else 404)


def test_a_hidden_book_is_not_suggested(client: Client) -> None:
    """A takedown also reaches the related books."""
    shown, hidden = make_edition("Emma"), make_edition("Persuasion")
    page = f"/api/books/{shown.work_id}"
    assert [related["title"] for related in client.get(page).json()["related"]] == ["Persuasion"]

    Work.objects.filter(pk=hidden.work_id).update(hidden_at=timezone.now())

    assert client.get(page).json()["related"] == []


def test_without_a_country_nothing_is_free(client: Client, settings: Settings) -> None:
    """A missing configuration offers less, not more."""
    settings.COUNTRY_HEADER = ""
    settings.DEFAULT_COUNTRY = ""
    make_edition("Emma")

    assert titles(client, availability="free") == []


def test_an_open_licence_is_named(client: Client) -> None:
    """A licensed book is not in the public domain, and says so."""
    edition = make_edition("Open Book")
    edition.licence = "cc-by"
    edition.licence_url = "https://creativecommons.org/licenses/by/4.0/"
    edition.save()

    [item] = search(client)["items"]
    [shown] = client.get(f"/api/books/{edition.work.pk}").json()["editions"]

    assert item["licence"] == "CC BY"
    assert (shown["licence"], shown["licence_url"]) == ("CC BY", edition.licence_url)


def test_a_file_changed_in_the_storage_is_not_sent(client: Client) -> None:
    """Readers only get the file that was checked."""
    file = make_edition().files.get()
    Path(file.content.path).write_bytes(b"evil")

    assert client.get(f"/api/files/{file.pk}/download").status_code == HTTPStatus.NOT_FOUND
