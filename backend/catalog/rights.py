"""The rules that decide whether an edition is free in a country.

Pure on purpose: no queries, no settings, no clock. The country and the date
are inputs, so a result can be reproduced and tested. When the facts do not
settle a case the answer is ``UNKNOWN``, which is never downloadable.

The rules are explained in ``.claude/rules/sources-and-rights.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from catalog.models import Rights

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import date


@dataclass(frozen=True)
class RightsHolder:
    """Someone whose rights an edition depends on.

    Attributes:
        name: The name shown in the reason.
        role: ``author``, or the role of a contributor to the edition.
        death_year: None when not known, also for someone still alive.
        published_year: The year their contribution was published: the work
            for an author, the edition for a translator or illustrator.
    """

    name: str
    role: str
    death_year: int | None = None
    published_year: int | None = None


@dataclass(frozen=True)
class Assessment:
    """The rights of an edition in a country, with the reason for readers."""

    status: Rights
    reason: str


@dataclass(frozen=True)
class CountryRules:
    """The copyright terms of one country.

    Attributes:
        name: The country as written in a sentence.
        term: Years of protection after the death, given the year of death.
        shortest_term: The smallest value ``term`` can return.
    """

    name: str
    term: Callable[[int], int]
    shortest_term: int


SPAIN_LAW_CHANGE = 1987


def spanish_term(death_year: int) -> int:
    """Return the years of protection in Spain after a death.

    Authors who died before 7 December 1987 keep the 80 years of the 1879
    law; later ones have 70. Only the year is known here, so the whole of
    1987 gets the longer term.

    Args:
        death_year: The year the person died.

    Returns:
        The years of protection, counted from 1 January after the death.
    """
    return 80 if death_year <= SPAIN_LAW_CHANGE else 70


COUNTRIES: dict[str, CountryRules] = {
    "ES": CountryRules(name="Spain", term=spanish_term, shortest_term=70),
}


def free_from(holder: RightsHolder, rules: CountryRules) -> int | None:
    """Return the year in which the rights of a person expire.

    Args:
        holder: The person.
        rules: The terms of the country.

    Returns:
        The year whose 1 January ends the protection, or None when the year
        of death is not known.
    """
    if holder.death_year is None:
        return None
    return holder.death_year + rules.term(holder.death_year) + 1


def still_protected(holder: RightsHolder, rules: CountryRules, year: int) -> bool:
    """Tell whether the rights of a person have not expired yet.

    Without a year of death, the year of publication settles recent books:
    the person is taken to be alive then, so the shortest term counted from
    it is a lower bound. A posthumous book can make that wrong, but the only
    consequence is reading "in copyright" instead of "unknown": neither can
    be downloaded.

    Args:
        holder: The person.
        rules: The terms of the country.
        year: The year to decide for.

    Returns:
        True when the rights still apply; False when they expired or when
        there is not enough to tell.
    """
    expiry = free_from(holder, rules)
    if expiry is not None:
        return expiry > year
    return holder.published_year is not None and holder.published_year + rules.shortest_term + 1 > year


def assess(
    holders: list[RightsHolder], *, is_translation: bool, open_licence: str, country: str, on: date
) -> Assessment:
    """Decide the rights of an edition in a country on a date.

    Args:
        holders: The authors of the work, and the translators and
            illustrators of the edition.
        is_translation: Whether the edition is not in the original language,
            or that language is not known. It then needs a translator.
        open_licence: The name of the open licence the source states, or an
            empty string.
        country: The ISO 3166-1 code of the country.
        on: The date to decide for.

    Returns:
        The status and a reason that a reader can understand.
    """
    if open_licence:
        return Assessment(Rights.FREE, f"This edition is published under {open_licence}, an open licence.")
    rules = COUNTRIES.get(country)
    if rules is None:
        return Assessment(Rights.UNKNOWN, "We have not checked the copyright terms of this country yet.")
    for holder in holders:
        if still_protected(holder, rules, on.year):
            return Assessment(Rights.COPYRIGHTED, protected_reason(holder, rules))
    doubt = missing_fact(holders, is_translation=is_translation)
    if doubt:
        return Assessment(Rights.UNKNOWN, doubt)
    last = max(holders, key=lambda holder: free_from(holder, rules) or 0)
    who = describe(last)
    return Assessment(
        Rights.FREE,
        f"{who[0].upper()}{who[1:]} died in {last.death_year}. In {rules.name}, copyright lasted "
        f"{rules.term(last.death_year or 0)} years after that, so this edition has been in the public domain "
        f"since {free_from(last, rules)}.",
    )


def missing_fact(holders: list[RightsHolder], *, is_translation: bool) -> str:
    """Find what stops anyone from saying that the rights expired.

    Args:
        holders: Everyone recorded with rights in the edition.
        is_translation: Whether the edition needs a translator.

    Returns:
        What is not known, as a sentence for the reader, or an empty string
        when every fact is there.
    """
    roles = {holder.role for holder in holders}
    if "author" not in roles:
        return "The author of this book is not known for certain."
    if is_translation and "translator" not in roles:
        return "This edition may be a translation, and we do not know who translated it."
    for holder in holders:
        if holder.death_year is None:
            return f"We do not know when {describe(holder)} died."
    return ""


def protected_reason(holder: RightsHolder, rules: CountryRules) -> str:
    """Explain why the rights of a person have not expired.

    Args:
        holder: The person whose rights still apply.
        rules: The terms of the country.

    Returns:
        One sentence for the reader.
    """
    expiry = free_from(holder, rules)
    if expiry is not None:
        return f"In {rules.name}, the rights of {describe(holder)} last until the end of {expiry - 1}."
    return (
        f"This was published in {holder.published_year}. In {rules.name}, the rights of {describe(holder)} last "
        f"for at least {rules.shortest_term} years after death."
    )


def describe(holder: RightsHolder) -> str:
    """Name a person, with the role when it is not the author.

    Args:
        holder: The person.

    Returns:
        ``Jane Austen`` or ``the translator Ana Ruiz``.
    """
    return holder.name if holder.role == "author" else f"the {holder.role} {holder.name}"
