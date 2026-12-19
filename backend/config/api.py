"""The public JSON API, built with Django Ninja and served under ``/api/``.

Each app adds its own router here as it grows. The OpenAPI schema at
``/api/openapi.json`` is the contract the web app generates its types from.
"""

from __future__ import annotations

from django.http import HttpRequest
from ninja import NinjaAPI, Schema

from accounts.api import router as accounts_router
from catalog.api import router as catalog_router
from library.api import router as library_router

api = NinjaAPI(title="La planta de Shiva API", version="0.1.0", urls_namespace="api")
api.add_router("", catalog_router)
api.add_router("", accounts_router)
api.add_router("", library_router)


class HealthOut(Schema):
    """Response of the health check."""

    status: str


@api.get("/health", response=HealthOut, tags=["meta"])
def health(request: HttpRequest) -> HealthOut:
    """Tell load balancers and the web app that the API is up.

    Returns:
        A fixed ``ok`` status.
    """
    return HealthOut(status="ok")
