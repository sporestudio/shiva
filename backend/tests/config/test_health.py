"""Tests of the health checks."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from django.db import OperationalError

if TYPE_CHECKING:
    from django.test import Client


@pytest.mark.django_db
def test_a_healthy_process_is_alive_and_ready(client: Client) -> None:
    """Asked by the address of the container, which is nobody's host name."""
    for check in ("live", "ready"):
        assert client.get(f"/health/{check}", headers={"host": "10.1.2.3"}).status_code == 200


def test_without_the_database_it_is_alive_but_not_ready(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    """Starting it again would not help: it only has to wait."""

    def fail() -> None:
        raise OperationalError

    monkeypatch.setattr("config.health.connection.cursor", fail)
    monkeypatch.setattr("config.health.connection.close", lambda: None)

    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 503
