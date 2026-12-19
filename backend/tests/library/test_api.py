"""Tests of the personal library, through the API."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, Any

import pytest
from django.db import IntegrityError
from django.utils import timezone

from accounts.models import User
from catalog.models import Rights
from library.models import LibraryEntry, Shelf
from tests.catalog.factories import make_edition

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django import DjangoAssertNumQueries
    from pytest_django.fixtures import Settings

    from catalog.models import Edition, File

pytestmark = pytest.mark.django_db


@pytest.fixture
def reader(client: Client) -> User:
    """Sign in a reader."""
    user = User.objects.create_user("reader@example.org", "a-quiet-corner")
    client.force_login(user, "django.contrib.auth.backends.ModelBackend")
    return user


def library(client: Client) -> list[dict[str, Any]]:
    """Return every entry of the signed-in reader."""
    response = client.get("/api/library")
    assert response.status_code == HTTPStatus.OK, response.content
    entries: list[dict[str, Any]] = response.json()
    return entries


def shelves(client: Client, edition: Edition) -> list[str]:
    """Return the shelves where the signed-in reader has a book."""
    found: list[str] = client.get(f"/api/library/books/{edition.work_id}").json()["shelves"]
    return found


def download(client: Client, file: File) -> None:
    """Download a file to the end, which closes it."""
    response = client.get(f"/api/files/{file.pk}/download")
    assert b"".join(response.streaming_content) == b"book"  # type: ignore[attr-defined]  # a streaming response


def url(edition: Edition, shelf: str) -> str:
    """Return the address of a book on a shelf."""
    return f"/api/library/books/{edition.work_id}/{shelf}"


def test_a_download_takes_the_book_to_its_shelf(client: Client, reader: User) -> None:
    """A signed-in download is kept with its format, once per book."""
    edition = make_edition(formats=["epub", "pdf"])
    client.put(url(edition, "to_read"))
    epub, pdf = edition.files.order_by("pk")

    download(client, epub)
    download(client, pdf)

    (entry,) = library(client)
    assert (entry["shelf"], entry["format"]) == ("downloaded", "pdf")
    assert entry["book"]["title"] == edition.title
    assert LibraryEntry.objects.filter(user=reader).count() == 1


def test_a_download_without_an_account_leaves_no_trace(client: Client) -> None:
    """Nothing is kept about a visitor who is not signed in."""
    download(client, make_edition().files.get())

    assert not LibraryEntry.objects.exists()


@pytest.mark.usefixtures("reader")
@pytest.mark.parametrize("shelf", ["to_read", "alert"])
def test_keeping_and_removing_a_book(client: Client, shelf: str) -> None:
    """Both work twice in a row with the same result."""
    edition = make_edition()

    for _ in range(2):
        assert client.put(url(edition, shelf)).status_code == HTTPStatus.NO_CONTENT
    assert shelves(client, edition) == [shelf]

    for _ in range(2):
        assert client.delete(url(edition, shelf)).status_code == HTTPStatus.NO_CONTENT
    assert shelves(client, edition) == []


@pytest.mark.usefixtures("reader")
def test_only_a_download_reaches_the_downloaded_shelf(client: Client) -> None:
    """The shelf cannot be filled by hand."""
    assert client.put(url(make_edition(), "downloaded")).status_code == HTTPStatus.UNPROCESSABLE_ENTITY


@pytest.mark.usefixtures("reader")
def test_a_book_that_does_not_exist_cannot_be_kept(client: Client) -> None:
    """The answer is a 404, as on the page of the book."""
    assert client.put("/api/library/books/999/to_read").status_code == HTTPStatus.NOT_FOUND


def test_a_reader_never_reaches_the_shelves_of_another(client: Client, reader: User) -> None:
    """Neither to see them nor to change them."""
    edition = make_edition()
    other = User.objects.create_user("other@example.org", "a-quiet-corner")
    LibraryEntry.objects.create(user=other, work=edition.work, shelf=Shelf.TO_READ)

    assert library(client) == []
    assert shelves(client, edition) == []
    client.delete(url(edition, "to_read"))

    assert LibraryEntry.objects.filter(user=other).count() == 1
    assert LibraryEntry.objects.filter(user=reader).count() == 0


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/library"),
        ("get", "/api/library/books/1"),
        ("put", "/api/library/books/1/to_read"),
        ("delete", "/api/library/books/1/to_read"),
    ],
)
def test_the_library_needs_a_session(client: Client, method: str, path: str) -> None:
    """There is no library without an account."""
    assert getattr(client, method)(path).status_code == HTTPStatus.UNAUTHORIZED


@pytest.mark.usefixtures("reader")
def test_the_library_shows_the_rights_of_today(client: Client) -> None:
    """A book that is no longer free stays on the shelf, with no download."""
    edition = make_edition()
    download(client, edition.files.get())

    edition.rights.update(status=Rights.COPYRIGHTED)

    (entry,) = library(client)
    assert (entry["book"]["availability"], entry["book"]["formats"]) == ("copyrighted", [])


@pytest.mark.usefixtures("reader")
def test_the_library_follows_the_country_of_the_visit(client: Client, settings: Settings) -> None:
    """The same shelf offers no download from a country where the book is not free."""
    settings.COUNTRY_HEADER = "X-Country"
    client.put(url(make_edition(), "to_read"))

    found = {
        country: client.get("/api/library", headers={"X-Country": country}).json()[0]["book"]["availability"]
        for country in ("ES", "FR")
    }

    assert found == {"ES": "free", "FR": "unknown"}


@pytest.mark.usefixtures("reader")
def test_a_takedown_hides_the_book_from_the_shelves(client: Client) -> None:
    """The entry waits, in case the takedown is undone."""
    edition = make_edition()
    client.put(url(edition, "to_read"))

    edition.hidden_at = timezone.now()
    edition.save()

    assert library(client) == []
    assert LibraryEntry.objects.exists()


@pytest.mark.usefixtures("reader")
def test_the_library_takes_the_same_queries_for_any_number_of_books(
    client: Client, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    """One book or many: the details are fetched together."""
    for title in ("Emma", "Persuasion", "Mansfield Park"):
        client.put(url(make_edition(title), "to_read"))

    # Session, user, entries, works, authors, editions, contributors, rights, files.
    with django_assert_num_queries(9):
        assert len(library(client)) == 3


def test_only_a_downloaded_entry_has_a_format(reader: User) -> None:
    """The database enforces it."""
    with pytest.raises(IntegrityError, match="library_format_only_when_downloaded"):
        LibraryEntry.objects.create(user=reader, work=make_edition().work, shelf=Shelf.ALERT, format="epub")


def test_deleting_the_account_empties_the_shelves(client: Client, reader: User) -> None:
    """The library and the alerts go with the account (GDPR)."""
    edition = make_edition()
    client.put(url(edition, "alert"))
    assert str(LibraryEntry.objects.get(user=reader)) == f"{edition.work} (Alert)"

    assert client.delete("/api/account").status_code == HTTPStatus.NO_CONTENT

    assert not LibraryEntry.objects.exists()
