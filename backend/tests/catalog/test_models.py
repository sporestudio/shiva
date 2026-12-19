"""Tests of the integrity rules that the database enforces."""

from __future__ import annotations

from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from catalog.models import Author, Contributor, Edition, File, Rights, RightsStatus, TakedownRequest
from catalog.services import index_work
from tests.catalog.factories import make_edition

pytestmark = pytest.mark.django_db


def test_a_source_record_maps_to_one_edition() -> None:
    """Ingesting the same record twice cannot duplicate an edition."""
    edition = make_edition()

    with pytest.raises(IntegrityError, match="edition_unique_in_source"), transaction.atomic():
        Edition.objects.create(
            work=edition.work,
            title="Again",
            language="en",
            source=edition.source,
            source_identifier=edition.source_identifier,
        )


def test_an_edition_has_one_status_per_country() -> None:
    """Two statuses for the same country would be ambiguous."""
    edition = make_edition(rights={"ES": Rights.FREE})

    with pytest.raises(IntegrityError, match="rights_unique_per_country"), transaction.atomic():
        RightsStatus.objects.create(edition=edition, country="ES", reason="Again", calculated_on=date(2026, 1, 1))


def test_country_codes_are_two_capital_letters() -> None:
    """A free text country would never match a visitor's."""
    edition = make_edition(rights={})

    with pytest.raises(IntegrityError, match="rights_country_is_iso_code"), transaction.atomic():
        RightsStatus.objects.create(edition=edition, country="es", reason="Lowercase", calculated_on=date(2026, 1, 1))


def test_rights_are_unknown_unless_stated() -> None:
    """A status created without a value must never read as free."""
    edition = make_edition(rights={})

    status = RightsStatus.objects.create(edition=edition, country="ES", reason="?", calculated_on=date(2026, 1, 1))

    assert status.status == Rights.UNKNOWN


def test_authors_cannot_die_before_they_are_born() -> None:
    """A swapped pair of years would give wrong rights."""
    with pytest.raises(IntegrityError, match="author_dies_after_birth"), transaction.atomic():
        Author.objects.create(name="Nobody", sort_name="Nobody", birth_year=1900, death_year=1800)


def test_index_work_covers_titles_of_editions_and_authors() -> None:
    """A translation is found by its own title and by the author."""
    edition = make_edition("Sense and Sensibility")
    Edition.objects.create(
        work=edition.work, title="Raison et Sensibilité", language="fr", source=edition.source, source_identifier="fr-1"
    )

    index_work(edition.work)

    assert edition.work.search_text == "sense and sensibility raison et sensibilite jane austen"


def test_records_describe_themselves() -> None:
    """The admin shows readable names."""
    edition = make_edition("Emma")
    translator = Contributor.objects.create(edition=edition, name="Ana Ruiz", role="translator")
    request = TakedownRequest(work=edition.work, work_title="Emma", reason="copyright")

    assert str(edition.work) == "Emma"
    assert str(edition.work.authors.get()) == "Jane Austen"
    assert str(edition.source) == "Test Source"
    assert str(File.objects.get()) == "Emma (en) EPUB"
    assert str(RightsStatus.objects.get()) == "Emma (en), ES: Free"
    assert str(translator) == "Ana Ruiz (Translator)"
    assert str(request) == "It should not be free: Emma"


def test_deleting_a_file_deletes_its_conversions() -> None:
    """A conversion must not outlive the file that a takedown removed."""
    edition = make_edition(formats=["epub", "pdf"])
    original = edition.files.get(format="epub")
    edition.files.filter(format="pdf").update(converted_from=original)

    original.delete()

    assert not File.objects.exists()


def test_a_conversion_comes_from_an_original_of_the_same_edition() -> None:
    """Chains, or an original elsewhere, would escape a takedown."""
    edition = make_edition(formats=["epub", "pdf"])
    original, conversion = edition.files.get(format="epub"), edition.files.get(format="pdf")
    conversion.converted_from = original
    conversion.clean()
    conversion.save()

    chained = File(edition=edition, format="azw3", converted_from=conversion)
    with pytest.raises(ValidationError, match="itself a conversion"):
        chained.clean()
    elsewhere = File(edition=make_edition("Emma"), format="pdf", converted_from=original)
    with pytest.raises(ValidationError, match="another edition"):
        elsewhere.clean()
