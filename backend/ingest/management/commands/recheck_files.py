"""Check the stored files again by hand."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ingest.records import SourceError
from ingest.services import recheck_files

if TYPE_CHECKING:
    from argparse import ArgumentParser


class Command(BaseCommand):
    """``manage.py recheck_files``, also ``make recheck``."""

    help = "Inspect the files that were checked longest ago, and hide the ones that do not pass."

    def add_arguments(self, parser: ArgumentParser) -> None:
        """Declare the options."""
        parser.add_argument("--files", type=int, default=settings.RECHECK_FILES_PER_RUN, help="Files to check.")

    def handle(self, *_args: object, files: int, **_options: object) -> None:
        """Run the checks.

        Raises:
            CommandError: The inspector failed, or another run is at it.
        """
        try:
            totals = recheck_files(files)
        except SourceError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(", ".join(f"{name}: {total}" for name, total in totals.items())))
