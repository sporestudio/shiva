"""What other apps need to know about the reader."""

from __future__ import annotations

from typing import TYPE_CHECKING

from accounts.models import User

if TYPE_CHECKING:
    from django.http import HttpRequest


def reader(request: HttpRequest) -> User:
    """Return the reader who makes a request that needs an account.

    Args:
        request: A request that passed ``django_auth``.

    Returns:
        The signed-in user.

    Raises:
        TypeError: Nobody is signed in: the endpoint lacks its ``auth``.
    """
    if not isinstance(request.user, User):
        msg = "This endpoint needs a signed-in reader."
        raise TypeError(msg)
    return request.user
