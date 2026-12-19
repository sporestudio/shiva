"""What other apps need to know about the reader."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import transaction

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


@transaction.atomic
def delete_reader(user: User) -> None:
    """Delete a reader and everything that belongs to them.

    The log of the admin site names each record by its text, which for a
    reader is the email address, and it would outlive the account.

    Args:
        user: The reader who leaves.
    """
    LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(User), object_id=str(user.pk)).delete()
    user.delete()
