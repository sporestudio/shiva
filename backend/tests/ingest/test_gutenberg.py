"""Tests of what the connector reads from a record of Project Gutenberg."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest

from ingest.gutenberg import display_name, read_book, read_catalog, sort_title
from ingest.records import SourceError
from tests.ingest.mirror import AUSTEN, Mirror, rdf

if TYPE_CHECKING:
    from pathlib import Path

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
        ("en", {"classes": ["PR", "PZ"]}),
        ("en", {"headings": ["Great Britain -- History -- Fiction"]}),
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
        # A class alone also holds studies, which may come from any language.
        ("", {"headings": ["Shakespeare, William, 1564-1616"]}),
        ("", {"headings": ["English drama -- History and criticism"]}),
        ("", {"headings": ["English poetry -- Middle English, 1100-1500"]}),
        ("", {"headings": ["English poetry -- Modernized versions"]}),
        ("", {"classes": ["PQ", "PR"]}),
        ("", {"title": "The Romance of Tristan, Done into English by a Friend"}),
        ("", {"title": "The Talisman, from the Russian of Alexander Pushkin"}),
        ("", {"more": "<dcterms:description>Retold for children.</dcterms:description>"}),
    ],
)
def test_the_original_language_is_only_stated_when_it_is_clear(expected: str, changes: dict[str, Any]) -> None:
    """Without it, the rights stay unknown and nothing is offered."""
    item = read_book(rdf(1, **changes))

    assert item is not None
    assert item.record.original_language == expected


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Allworth Abbey : $b or, Eudora", "Allworth Abbey: or, Eudora"),
        ("Emma; $b A Novel", "Emma; A Novel"),
        ("Emma = $b Emma", "Emma = Emma"),
        ("Emma $c by Jane Austen", "Emma by Jane Austen"),
        ("How to Live on $10 a Week", "How to Live on $10 a Week"),
        ("Guerre et paix : roman", "Guerre et paix : roman"),
    ],
)
def test_titles_lose_the_codes_of_library_records(title: str, expected: str) -> None:
    """A reader would not know what they are."""
    item = read_book(rdf(1, title))

    assert item is not None
    assert item.record.title == expected


def test_a_sign_of_a_translation_is_kept() -> None:
    """Another edition may settle the original language, and this one still needs its translator."""
    plain, signed = read_book(rdf(1)), read_book(rdf(2, "Emma, from the French of Madame Dupont"))

    assert plain is not None
    assert signed is not None
    assert (plain.record.may_be_translated, signed.record.may_be_translated) == (False, True)
    modernised = read_book(rdf(3, headings=["English poetry -- Modernized versions"]))
    assert modernised is not None
    assert modernised.record.may_be_translated


def test_a_person_with_two_roles_is_read_in_both() -> None:
    """The catalog describes them once, and refers to them the second time."""
    reference = '<marcrel:trl rdf:resource="2009/agents/506"/><marcrel:edt rdf:resource="2009/agents/999"/>'
    item = read_book(rdf(1, authors=[ORMSBY], more=reference))

    assert item is not None
    people = [(entry.person.name, entry.role, entry.person.death_year) for entry in item.record.contributors]
    assert people[0] == ("John Ormsby", "translator", 1895)
    # Nobody describes the other one: without a year, the rights are unknown.
    assert (people[1][0], people[1][2]) == ("Unnamed", None)


def test_two_people_with_one_name_count_as_the_one_who_lasts_longer() -> None:
    """Only one of them fits in the catalog."""
    item = read_book(rdf(1, others=[("ill", ("1", "Smith, John", 1800, year)) for year in (1870, 1960, 1890)]))

    assert item is not None
    assert [entry.person.death_year for entry in item.record.contributors] == [1960]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Introduction by Henry Morley -- The Vision", ["Unnamed"]),
        ("With explanatory notes written by a friend", ["Unnamed"]),
        ("With notes by the author", []),
        ("Notes on a journey", []),
    ],
)
def test_somebody_that_no_role_names_is_not_forgotten(text: str, expected: list[str]) -> None:
    """Nobody knows their year of death, so the rights stay unknown."""
    item = read_book(rdf(1, more=f"<dcterms:tableOfContents>{text}</dcterms:tableOfContents>"))

    assert item is not None
    assert [entry.person.name for entry in item.record.contributors] == expected


def test_a_broken_archive_is_an_error(tmp_path: Path) -> None:
    """A catalog cut short must not be read as a shorter catalog."""
    path = tmp_path / "catalog.tar.bz2"
    content = Mirror({number: rdf(number) for number in range(50)}).archive()
    path.write_bytes(content[: len(content) // 2])

    with pytest.raises(SourceError, match="cannot be read"):
        list(read_catalog(path))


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
