"""Fixtures for the whole suite."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django.fixtures import Settings


@pytest.fixture(autouse=True)
def everybody_in_spain(settings: Settings) -> None:
    """Fix the country, whatever the local .env says."""
    settings.COUNTRY_HEADER = ""
    settings.DEFAULT_COUNTRY = "ES"


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> None:
    """Keep the files that tests create out of the development media folder."""
    settings.MEDIA_ROOT = tmp_path
