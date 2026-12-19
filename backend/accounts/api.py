"""Endpoints of the signed-in reader: preferences and deleting the account.

Joining, signing in and resetting the password are served by allauth, under
``/_allauth/``.
"""

from __future__ import annotations

from typing import Annotated

from django.contrib.auth import logout
from django.http import HttpRequest
from ninja import Router, Schema, Status
from ninja.security import django_auth
from pydantic import Field

from accounts.models import User
from accounts.services import delete_reader, reader
from catalog.models import FileFormat
from config.http import not_shared

router = Router(tags=["account"], auth=django_auth)


class Preferences(Schema):
    """What the reader can change. An empty language means any language."""

    preferred_format: FileFormat
    book_language: Annotated[str, Field(pattern=r"^([a-z]{2,3})?$")]
    email_alerts: bool


class AccountOut(Preferences):
    """The account of the signed-in reader."""

    email: str


@router.get("/account", response=AccountOut, summary="The signed-in reader")
@not_shared
def get_account(request: HttpRequest) -> User:
    """Return the account, or 401 when nobody is signed in.

    Returns:
        The email address and the preferences.
    """
    return reader(request)


@router.put("/account/preferences", response=AccountOut, summary="Change the preferences")
@not_shared
def update_preferences(request: HttpRequest, preferences: Preferences) -> User:
    """Replace the preferences of the reader.

    Returns:
        The account after the change.
    """
    user = reader(request)
    values = preferences.dict()
    for name, value in values.items():
        setattr(user, name, value)
    user.save(update_fields=list(values))
    return user


@router.delete("/account", response={204: None}, summary="Delete the account and its data")
@not_shared
def delete_account(request: HttpRequest) -> Status[None]:
    """Delete the reader and everything that belongs to them, at once.

    Returns:
        Nothing: the session is closed too.
    """
    user = reader(request)
    logout(request)
    delete_reader(user)
    return Status(204, None)
