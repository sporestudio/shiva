"""Tests of the account: joining, preferences and deletion, through the API."""

from __future__ import annotations

import re
from http import HTTPStatus
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote

import pytest
from allauth.account.models import EmailAddress
from django.contrib.admin.models import LogEntry
from django.test import Client
from django.urls import reverse

from accounts.models import User

if TYPE_CHECKING:
    from django.core.mail import EmailMessage

pytestmark = pytest.mark.django_db

AUTH = "/_allauth/browser/v1/auth"
EMAIL = "reader@example.org"
PASSWORD = "a-quiet-corner"  # noqa: S105 - only for the tests


@pytest.fixture
def reader(client: Client) -> User:
    """Sign in a reader with a confirmed address."""
    user = User.objects.create_user(EMAIL, PASSWORD)
    EmailAddress.objects.create(user=user, email=EMAIL, primary=True, verified=True)
    client.force_login(user, "django.contrib.auth.backends.ModelBackend")
    return user


def post(client: Client, path: str, **data: Any) -> Any:  # noqa: ANN401 - the test client's response has no public type
    """Send JSON to allauth."""
    return client.post(f"{AUTH}/{path}", data, content_type="application/json")


def key_in(message: EmailMessage, page: str) -> str:
    """Return the key of the link that an email carries."""
    found = re.search(rf"{page}/(\S+)", str(message.body))
    assert found
    return unquote(found[1])


def test_joining_needs_a_confirmed_address(client: Client, mailoutbox: list[EmailMessage]) -> None:
    """A reader joins, opens the link in the email and can then sign in."""
    joined = post(client, "signup", email=EMAIL, password=PASSWORD, terms=True)

    assert joined.status_code == HTTPStatus.UNAUTHORIZED
    user = User.objects.get()
    assert user.terms_accepted_at is not None
    assert mailoutbox[0].subject == "Confirm your email address"
    assert "La planta de Shiva" in str(mailoutbox[0].body)

    post(client, "email/verify", key=key_in(mailoutbox[0], "account/verify-email"))
    signed_in = post(Client(), "login", email=EMAIL, password=PASSWORD)

    assert signed_in.status_code == HTTPStatus.OK


def test_joining_needs_the_terms(client: Client) -> None:
    """The box on the form is not enough: the server checks it too."""
    response = post(client, "signup", email=EMAIL, password=PASSWORD)

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert not User.objects.exists()


def test_joining_does_not_tell_who_has_an_account(client: Client, mailoutbox: list[EmailMessage], reader: User) -> None:
    """A taken address gets the same answer as a new one; its owner gets an email."""
    client.logout()

    taken = post(client, "signup", email=reader.email, password=PASSWORD, terms=True)
    new = post(Client(), "signup", email="other@example.org", password=PASSWORD, terms=True)

    assert (taken.status_code, taken.json()) == (new.status_code, new.json())
    assert "already" in str(mailoutbox[0].body)


def test_password_reset(client: Client, mailoutbox: list[EmailMessage], reader: User) -> None:
    """The link in the email changes the password."""
    client.logout()
    post(client, "password/request", email=reader.email)

    post(client, "password/reset", key=key_in(mailoutbox[0], "account/password/reset"), password="another-corner")  # noqa: S106 - only for the test

    reader.refresh_from_db()
    assert reader.check_password("another-corner")


@pytest.mark.parametrize("method", ["get", "delete"])
def test_the_account_needs_a_session(client: Client, method: str) -> None:
    """Nobody signed in, nothing to see or delete."""
    assert getattr(client, method)("/api/account").status_code == HTTPStatus.UNAUTHORIZED


def test_a_reader_sees_and_changes_their_preferences(client: Client, reader: User) -> None:
    """The account starts with the defaults and keeps what the reader picks."""
    assert client.get("/api/account").json() == {
        "email": EMAIL,
        "preferred_format": "epub",
        "book_language": "",
        "email_alerts": True,
    }

    preferences = {"preferred_format": "pdf", "book_language": "fr", "email_alerts": False}
    response = client.put("/api/account/preferences", preferences, content_type="application/json")

    assert response.json() == {"email": EMAIL, **preferences}
    reader.refresh_from_db()
    assert reader.book_language == "fr"


def test_invalid_preferences_are_rejected(client: Client, reader: User) -> None:
    """A language must look like a language code."""
    preferences = {"preferred_format": "epub", "book_language": "French", "email_alerts": True}

    response = client.put("/api/account/preferences", preferences, content_type="application/json")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    reader.refresh_from_db()
    assert not reader.book_language


def test_deleting_the_account_deletes_its_data(client: Client, reader: User) -> None:
    """The user, their addresses and their session are gone at once."""
    response = client.delete("/api/account")

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert not User.objects.filter(pk=reader.pk).exists()
    assert not EmailAddress.objects.exists()
    assert client.get("/api/account").status_code == HTTPStatus.UNAUTHORIZED


def test_deleting_the_account_clears_the_log_of_the_admin_site(client: Client, admin_client: Client) -> None:
    """The log names readers by their address, so their entries go too."""
    page = reverse("admin:accounts_user_add")
    for email in (EMAIL, "other@example.org"):
        admin_client.post(
            page, {"email": email, "password1": PASSWORD, "password2": PASSWORD, "usable_password": "true"}
        )
    assert LogEntry.objects.filter(object_repr=EMAIL).exists()
    client.force_login(User.objects.get(email=EMAIL), "django.contrib.auth.backends.ModelBackend")

    assert client.delete("/api/account").status_code == HTTPStatus.NO_CONTENT

    assert list(LogEntry.objects.values_list("object_repr", flat=True)) == ["other@example.org"]


def test_deleting_the_account_needs_the_csrf_token(reader: User) -> None:
    """Another site cannot delete an account with a form."""
    client = Client(enforce_csrf_checks=True)
    client.force_login(reader, "django.contrib.auth.backends.ModelBackend")

    assert client.delete("/api/account").status_code == HTTPStatus.FORBIDDEN
    assert User.objects.filter(pk=reader.pk).exists()
