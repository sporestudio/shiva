"""Tests of what the connector reads from a record of Project Gutenberg."""

from __future__ import annotations

from typing import Any

import pytest

from ingest.gutenberg import display_name, read_book, sort_title
from tests.ingest.mirror import AUSTEN, rdf

CERVANTES = ("505", "Cervantes Saavedra, Miguel de", 1547, 1616)
ORMSBY = ("506", "Ormsby, John", 1829, 1895)


def test_a_book_is_read_with_its_people() -> None:
    """The roles decide who counts as an author."""
    content = rdf(
        996,
        "Don Quixote\nVolume 1 & 2",
        authors=[CERVANTES],
        others=[("trl", ORMSBY), ("ill", ("7", "Doré, Gustave", 1832, 1883)), ("aui", ("8", "Somebody", None, None))],
        classes=["PQ"],
        downloads=321,
    )

    item = read_book(content)

    assert item is not None
    record = item.record
    assert (record.identifier, record.title, record.language) == ("996", "Don Quixote: Volume 1 & 2", "en")
    assert record.url == "https://www.gutenberg.org/ebooks/996"
    assert [(person.name, person.death_year) for person in record.authors] == [("Miguel de Cervantes Saavedra", 1616)]
    assert [(entry.person.name, entry.role, entry.person.death_year) for entry in record.contributors] == [
        ("John Ormsby", "translator", 1895),
        ("Gustave Doré", "illustrator", 1883),
        ("Somebody", "contributor", None),
    ]
    assert record.subjects == ("England -- Fiction",)
    assert item.downloads == 321


@pytest.mark.parametrize(
    "changes",
    [
        {"rights": "Copyrighted. Read the copyright notice inside this book for details."},
        {"kind": "Sound"},
        {"languages": ["en", "fr"]},
        {"languages": []},
        {"title": " "},
    ],
)
def test_what_we_cannot_use_is_left_out(changes: dict[str, Any]) -> None:
    """Only texts in one language, in the public domain of the United States."""
    assert read_book(rdf(1, **changes)) is None


@pytest.mark.parametrize(
    ("expected", "changes"),
    [
        ("en", {"classes": ["PS"]}),
        ("en", {"classes": [], "headings": ["English poetry -- 19th century"]}),
        ("es", {"classes": ["PQ"], "headings": ["Spanish drama"], "languages": ["es"]}),
        # The class says Romance literature, which may be a translation.
        ("", {"classes": ["PQ"], "languages": ["es"]}),
        ("", {"classes": ["PQ"], "headings": ["French fiction"]}),
        ("", {"classes": ["PR"], "languages": ["fr"]}),
        ("", {"classes": ["PR"], "others": [("trl", ORMSBY)]}),
        ("", {"classes": ["PR"], "headings": ["Epic poetry -- Translations into English"]}),
        ("", {"classes": ["PR"], "title": "Beowulf, translated out of the Old English"}),
        ("", {"classes": ["PR"], "headings": ["French literature -- History"]}),
        ("", {"classes": ["DA"]}),
    ],
)
def test_the_original_language_is_only_stated_when_it_is_clear(expected: str, changes: dict[str, Any]) -> None:
    """Without it, the rights stay unknown and nothing is offered."""
    item = read_book(rdf(1, **changes))

    assert item is not None
    assert item.record.original_language == expected


def test_years_that_contradict_each_other_are_left_out() -> None:
    """A wrong year must not decide the rights."""
    item = read_book(rdf(1, authors=[("1", "Nobody", 1900, 1817)]))

    assert item is not None
    assert (item.record.authors[0].birth_year, item.record.authors[0].death_year) == (None, None)


@pytest.mark.parametrize(
    ("sort_name", "expected"),
    [
        (AUSTEN[1], "Jane Austen"),
        ("Hall, J. Lesslie (John Lesslie)", "J. Lesslie Hall"),
        ("Homer", "Homer"),
        ("King, Martin Luther, Jr.", "Martin Luther King, Jr."),
        ("Doyle, Arthur Conan, Sir", "Arthur Conan Doyle"),
        ("Catherine II, Empress of Russia", "Catherine II, Empress of Russia"),
    ],
)
def test_names_read_as_on_a_cover(sort_name: str, expected: str) -> None:
    """The catalog writes them as in an index."""
    assert display_name(sort_name) == expected


@pytest.mark.parametrize(
    ("title", "language", "expected"),
    [("The Raven", "en", "Raven, The"), ("La Regenta", "es", "Regenta, La"), ("Die Hard", "en", "Die Hard")],
)
def test_articles_do_not_count_to_sort(title: str, language: str, expected: str) -> None:
    """Each language has its own."""
    assert sort_title(title, language) == expected
