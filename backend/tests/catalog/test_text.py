"""Tests of the search text normalisation."""

from __future__ import annotations

import pytest

from catalog.text import normalize


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Charlotte Brontë", "charlotte bronte"),
        ("  Moby-Dick; or, The Whale ", "moby dick or the whale"),
        ("STRASSE straße", "strasse strasse"),
        ("Война и мир", "воина и мир"),
        ("...", ""),
    ],
)
def test_normalize_drops_case_accents_and_punctuation(text: str, expected: str) -> None:
    """Both sides of a search compare the same plain words."""
    assert normalize(text) == expected
