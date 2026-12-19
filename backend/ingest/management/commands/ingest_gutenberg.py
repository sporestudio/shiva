"""Run the ingest of Project Gutenberg by hand."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ingest.records import SourceError
from ingest.services import ingest_gutenberg

if TYPE_CHECKING:
    from argparse import ArgumentParser


class Command(BaseCommand):
    """``manage.py ingest_gutenberg``, also ``make ingest``."""

    help = "Read the catalog of Project Gutenberg and copy its most read free books."

    def add_arguments(self, parser: ArgumentParser) -> None:
        """Declare the options."""
        parser.add_argument("--files", type=int, default=settings.INGEST_FILES_PER_RUN, help="Books to copy.")
        parser.add_argument("--catalog", type=Path, help="A copy of rdf-files.tar.bz2, instead of fetching it.")

    def handle(self, *_args: object, files: int, catalog: Path | None, **_options: object) -> None:
        """Run the ingest.

        Raises:
            CommandError: The source failed, or another run is at it.
        """
        try:
            totals = ingest_gutenberg(files, catalog)
        except SourceError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(", ".join(f"{name}: {total}" for name, total in totals.items())))
