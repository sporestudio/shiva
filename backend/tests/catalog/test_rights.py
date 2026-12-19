"""Tests of the rights rules, table by table, with their edges."""

from __future__ import annotations

from datetime import date

import pytest

from catalog.models import Contributor, Rights, RightsStatus
from catalog.rights import RightsHolder, assess
from catalog.services import update_rights
from tests.catalog.factories import make_author, make_edition

TODAY = date(2026, 12, 19)
AUSTEN = RightsHolder("Jane Austen", "author", 1817, 1813)


def author(death_year: int | None, published_year: int | None = None) -> RightsHolder:
    """Build an author with the given years."""
    return RightsHolder("Ana Ruiz", "author", death_year, published_year)


def translator(death_year: int | None, published_year: int | None = None) -> RightsHolder:
    """Build a translator with the given years."""
    return RightsHolder("Luis Vega", "translator", death_year, published_year)


@pytest.mark.parametrize(
    ("holders", "on", "expected"),
    [
        pytest.param([author(1945)], date(2025, 12, 31), Rights.COPYRIGHTED, id="last protected day"),
        pytest.param([author(1945)], date(2026, 1, 1), Rights.FREE, id="free on 1 January, 80 years later"),
        pytest.param([author(1946)], date(2026, 12, 31), Rights.COPYRIGHTED, id="died 1946, still 2026"),
        pytest.param([author(1946)], date(2027, 1, 1), Rights.FREE, id="died 1946, from 2027"),
        pytest.param([author(1987)], date(2067, 12, 31), Rights.COPYRIGHTED, id="1987 gets the longer term"),
        pytest.param([author(1987)], date(2068, 1, 1), Rights.FREE, id="1987 after 80 years"),
        pytest.param([author(1988)], date(2058, 12, 31), Rights.COPYRIGHTED, id="1988 within 70 years"),
        pytest.param([author(1988)], date(2059, 1, 1), Rights.FREE, id="1988 after 70 years"),
        pytest.param([author(None)], TODAY, Rights.UNKNOWN, id="no years at all"),
        pytest.param([author(None, 1997)], TODAY, Rights.COPYRIGHTED, id="published too recently to be free"),
        pytest.param([author(None, 1955)], date(2025, 12, 31), Rights.COPYRIGHTED, id="published 1955, last year"),
        pytest.param([author(None, 1955)], date(2026, 1, 1), Rights.UNKNOWN, id="published 1955, nothing certain"),
        pytest.param([author(1817, 1997)], TODAY, Rights.FREE, id="the year of death wins over a late edition"),
        pytest.param([], TODAY, Rights.UNKNOWN, id="no author"),
        pytest.param([translator(1800)], TODAY, Rights.UNKNOWN, id="only a translator"),
        pytest.param([AUSTEN, author(1960)], TODAY, Rights.COPYRIGHTED, id="one of two authors protected"),
        pytest.param([AUSTEN, translator(1832)], TODAY, Rights.FREE, id="old translation"),
        pytest.param([AUSTEN, translator(1990)], TODAY, Rights.COPYRIGHTED, id="translator still protected"),
        pytest.param([AUSTEN, translator(None)], TODAY, Rights.UNKNOWN, id="translator's death unknown"),
        pytest.param([AUSTEN, translator(None, 2010)], TODAY, Rights.COPYRIGHTED, id="recent translation"),
        pytest.param([author(None), translator(1990)], TODAY, Rights.COPYRIGHTED, id="protected beats unknown"),
    ],
)
def test_rights_in_spain(holders: list[RightsHolder], on: date, expected: Rights) -> None:
    """The terms of Spain, for every person with rights in the edition."""
    assert assess(holders, is_translation=False, open_licence="", country="ES", on=on).status == expected


@pytest.mark.parametrize("country", ["FR", "US", "", "XX"])
def test_countries_without_a_table_are_unknown(country: str) -> None:
    """Being free in Spain says nothing about another country."""
    assert assess([AUSTEN], is_translation=False, open_licence="", country=country, on=TODAY).status == Rights.UNKNOWN


def test_an_open_licence_is_free_whoever_wrote_it() -> None:
    """The rights holders already gave permission."""
    result = assess([author(None, 1980)], is_translation=False, open_licence="CC BY", country="ES", on=TODAY)

    assert result.status == Rights.FREE
    assert result.reason == "This edition is published under CC BY, an open licence."


@pytest.mark.parametrize(
    ("holders", "reason"),
    [
        (
            [AUSTEN],
            (
                "Jane Austen died in 1817. In Spain, copyright lasted 80 years after that, "
                "so this edition has been in the public domain since 1898."
            ),
        ),
        (
            [AUSTEN, translator(1832)],
            (
                "The translator Luis Vega died in 1832. In Spain, copyright lasted 80 years after that, "
                "so this edition has been in the public domain since 1913."
            ),
        ),
        ([author(1950)], "In Spain, the rights of Ana Ruiz last until the end of 2030."),
        (
            [author(None, 1997)],
            "This was published in 1997. In Spain, the rights of Ana Ruiz last for at least 70 years after death.",
        ),
        ([AUSTEN, translator(None)], "We do not know when the translator Luis Vega died."),
    ],
)
def test_reasons_explain_the_rule_that_decided(holders: list[RightsHolder], reason: str) -> None:
    """The reason is shown to readers as it is."""
    assert assess(holders, is_translation=False, open_licence="", country="ES", on=TODAY).reason == reason


@pytest.mark.django_db
def test_update_rights_counts_contributors_and_can_be_repeated() -> None:
    """A protected translator blocks the edition; a second run adds no rows."""
    edition = make_edition("Madame Bovary", author=make_author("Gustave Flaubert", 1880), rights={})
    update_rights(edition, TODAY)
    assert RightsStatus.objects.get().status == Rights.FREE

    Contributor.objects.create(edition=edition, name="Lydia Davis", role="translator")
    edition.year = 2010
    edition.save()
    update_rights(edition, TODAY)

    status = RightsStatus.objects.get()
    assert status.status == Rights.COPYRIGHTED
    assert status.calculated_on == TODAY


@pytest.mark.django_db
def test_update_rights_uses_the_licence_of_the_edition() -> None:
    """An openly licensed edition of a living author is free."""
    edition = make_edition("Open Book", author=make_author("Nobody Yet", None), rights={})
    edition.licence = "cc-by"
    edition.save()

    update_rights(edition, TODAY)

    assert RightsStatus.objects.get().status == Rights.FREE


@pytest.mark.parametrize(
    ("holders", "expected"),
    [
        pytest.param([AUSTEN], Rights.UNKNOWN, id="translator not recorded"),
        pytest.param([AUSTEN, RightsHolder("Eva Gil", "illustrator", 1850)], Rights.UNKNOWN, id="only an illustrator"),
        pytest.param([AUSTEN, translator(1832)], Rights.FREE, id="translator recorded"),
        pytest.param([author(1990)], Rights.COPYRIGHTED, id="author still protected"),
    ],
)
def test_a_translation_needs_its_translator(holders: list[RightsHolder], expected: Rights) -> None:
    """A translation without a translator has rights nobody has checked."""
    assert assess(holders, is_translation=True, open_licence="", country="ES", on=TODAY).status == expected


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("original", "language", "expected"),
    [("en", "en", Rights.FREE), ("en", "fr", Rights.UNKNOWN), ("", "en", Rights.UNKNOWN)],
)
def test_the_languages_tell_a_translation(original: str, language: str, expected: Rights) -> None:
    """An edition in another language, or of an unknown original, is a translation."""
    edition = make_edition("Emma", language=language, rights={})
    edition.work.original_language = original
    edition.work.save()

    update_rights(edition, TODAY)

    assert edition.rights.get().status == expected
