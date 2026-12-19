"""The country a request comes from, which decides what can be downloaded."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from django.conf import settings

if TYPE_CHECKING:
    from django.http import HttpRequest

COUNTRY_CODE = re.compile(r"[A-Z]{2}")


def visitor_country(request: HttpRequest) -> str:
    """Return the country of the visitor.

    In production the proxy in front of the site states it in the header
    named by ``COUNTRY_HEADER``, and must overwrite whatever the visitor
    sent. Without a valid header the country is unknown and nothing can be
    downloaded. ``DEFAULT_COUNTRY`` only applies when no header is
    configured, as in development.

    Args:
        request: The request, from the browser or from the web server.

    Returns:
        An ISO 3166-1 code such as ``ES``, or an empty string.
    """
    if not settings.COUNTRY_HEADER:
        return settings.DEFAULT_COUNTRY
    code = request.headers.get(settings.COUNTRY_HEADER, "").strip().upper()
    return code if COUNTRY_CODE.fullmatch(code) else ""
