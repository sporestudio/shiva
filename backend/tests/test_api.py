"""Tests of the API root: routing and the health check."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from django.test import Client


def test_health_reports_ok(client: Client) -> None:
    """The health check answers 200 with an ``ok`` status."""
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_schema_is_published(client: Client) -> None:
    """The OpenAPI schema the web app generates its types from is served."""
    response = client.get("/api/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "La planta de Shiva API"
