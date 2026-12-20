"""Answers to the platform: is this process alive, and can it work?"""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import DatabaseError, connection
from django.http import HttpResponse

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import HttpRequest
    from django.http.response import HttpResponseBase


def health(get_response: Callable[[HttpRequest], HttpResponseBase]) -> Callable[[HttpRequest], HttpResponseBase]:
    """Answer the health checks before any other middleware.

    The platform asks by the address of the container, which is not in
    ``ALLOWED_HOSTS``.

    Args:
        get_response: The rest of the site.

    Returns:
        The middleware. ``/health/live`` fails when the process has to be
        started again, and ``/health/ready`` when it must get no visitors.
    """

    def middleware(request: HttpRequest) -> HttpResponseBase:
        if request.path == "/health/live":
            return HttpResponse("alive")
        if request.path == "/health/ready":
            return HttpResponse("ready") if database_answers() else HttpResponse("no database", status=503)
        return get_response(request)

    return middleware


def database_answers() -> bool:
    """Ask PostgreSQL for nothing.

    Returns:
        Whether it answers.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        connection.close()  # A broken one would fail again after the database is back.
        return False
    return True
