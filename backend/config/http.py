"""Pieces that the API routers of every app share."""

from __future__ import annotations

from django.views.decorators.cache import cache_control
from ninja.decorators import decorate_view

# For answers that depend on the country or on the reader: no shared cache may
# keep them.
not_shared = decorate_view(cache_control(private=True, no_store=True))
