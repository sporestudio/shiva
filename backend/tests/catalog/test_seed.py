"""Tests of the development sample."""

from __future__ import annotations

import zipfile
from typing import TYPE_CHECKING

import pytest
from django.core.management import CommandError, call_command

from catalog.models import Edition, File, RightsStatus, Work

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db


def test_the_sample_shows_every_case_and_can_be_loaded_twice(settings: Settings) -> None:
    """Free, protected and unknown books, without duplicates."""
    settings.DEBUG = True
    call_command("seed_catalog", verbosity=0)
    before = (Work.objects.count(), Edition.objects.count(), File.objects.count())

    call_command("seed_catalog", verbosity=0)

    assert (Work.objects.count(), Edition.objects.count(), File.objects.count()) == before
    by_title = dict(RightsStatus.objects.filter(country="ES").values_list("edition__title", "status"))
    assert by_title["Pride and Prejudice"] == "free"
    assert by_title["Raison et Sensibilité"] == "free"
    assert by_title["Jane Austen: A Life"] == "copyrighted"
    assert by_title["Nineteen Eighty-Four"] == "copyrighted"
    assert by_title["Madame Bovary"] == "copyrighted"
    assert by_title["The Adventures of Pinocchio"] == "unknown"


def test_the_sample_files_say_what_they_are(settings: Settings) -> None:
    """Nobody can mistake a made-up file for the book."""
    settings.DEBUG = True
    call_command("seed_catalog", verbosity=0)

    epub = File.objects.filter(format="epub").first()
    pdf = File.objects.filter(format="pdf").first()

    assert epub is not None
    assert pdf is not None
    with epub.content.open("rb") as content, zipfile.ZipFile(content) as book:
        assert book.namelist()[0] == "mimetype"
        assert b"does not contain the book" in book.read("text.xhtml")
    with pdf.content.open("rb") as content:
        assert b"does not contain the book" in content.read()


def test_the_sample_never_loads_outside_development(settings: Settings) -> None:
    """Made-up files must not reach readers."""
    settings.DEBUG = False

    with pytest.raises(CommandError, match="DJANGO_DEBUG"):
        call_command("seed_catalog")
