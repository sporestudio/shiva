"""Tests of the reports of problems, from the form to the admin site."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.urls import reverse
from django.utils import timezone

from catalog.api import REPORT_RATE
from catalog.models import Rights, TakedownRequest
from tests.catalog.factories import make_edition

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db


def report(client: Client, book_id: int, *, address: str = "192.0.2.1", **changes: str) -> int:
    """Send a report about a book, with the given changes, and return the status."""
    body = {"reason": "copyright", "message": "I translated it.", **changes}
    response = client.post(
        f"/api/books/{book_id}/reports", body, content_type="application/json", headers={"X-Forwarded-For": address}
    )
    return response.status_code


@pytest.mark.parametrize("rights", [Rights.FREE, Rights.COPYRIGHTED, Rights.UNKNOWN])
def test_anybody_can_report_any_book(client: Client, rights: Rights) -> None:
    """No account and no address are needed, whatever the rights of the book."""
    work = make_edition(rights={"ES": rights}).work

    assert report(client, work.pk, message="  I translated it.\nAna  ") == HTTPStatus.NO_CONTENT

    saved = TakedownRequest.objects.get()
    assert (saved.work, saved.work_title) == (work, work.title)
    assert (saved.reason, saved.message, saved.contact_email) == ("copyright", "I translated it.\nAna", "")
    assert saved.status == TakedownRequest.Status.OPEN


def test_the_address_is_kept_only_when_given(client: Client) -> None:
    """It is there to answer the report."""
    assert report(client, make_edition().work_id, contact_email="ana@example.org") == HTTPStatus.NO_CONTENT

    assert TakedownRequest.objects.get().contact_email == "ana@example.org"


@pytest.mark.parametrize(
    "changes",
    [
        {"reason": "boredom"},
        {"message": "   "},
        {"message": "x" * 4001},
        {"message": "a\x00b"},
        {"contact_email": "ana"},
        {"contact_email": "a" * 250 + "@example.org"},
    ],
)
def test_an_invalid_report_is_refused(client: Client, changes: dict[str, str]) -> None:
    """The answer is a 422 and nothing is kept."""
    assert report(client, make_edition().work_id, **changes) == HTTPStatus.UNPROCESSABLE_ENTITY
    assert not TakedownRequest.objects.exists()


def test_a_book_that_is_not_shown_cannot_be_reported(client: Client) -> None:
    """A hidden book answers like one that does not exist."""
    work = make_edition().work
    work.hidden_at = timezone.now()
    work.save()

    assert report(client, work.pk) == HTTPStatus.NOT_FOUND
    assert report(client, 999) == HTTPStatus.NOT_FOUND


def test_reports_are_limited_by_address(client: Client, settings: Settings) -> None:
    """One visitor cannot flood the admin site, nor stop the others."""
    settings.NINJA_NUM_PROXIES = 1
    book_id = make_edition().work_id
    limit = int(REPORT_RATE.split("/", maxsplit=1)[0])

    statuses = [report(client, book_id) for _ in range(limit + 1)]

    assert statuses == [HTTPStatus.NO_CONTENT] * limit + [HTTPStatus.TOO_MANY_REQUESTS]
    assert report(client, book_id, address="192.0.2.2") == HTTPStatus.NO_CONTENT


def test_a_report_can_take_the_book_down_at_once(client: Client, admin_client: Client) -> None:
    """From the form to the takedown: the book and its file are gone for readers."""
    edition = make_edition()
    book, file = f"/api/books/{edition.work_id}", f"/api/files/{edition.files.get().pk}/download"
    report(client, edition.work_id)
    reports = reverse("admin:catalog_takedownrequest_changelist")
    assert edition.work.title in admin_client.get(reports).content.decode()

    chosen = {"action": "accept_and_hide", "_selected_action": [TakedownRequest.objects.get().pk]}
    admin_client.post(reports, chosen)

    assert client.get(book).status_code == HTTPStatus.NOT_FOUND
    assert client.get(file).status_code == HTTPStatus.NOT_FOUND
