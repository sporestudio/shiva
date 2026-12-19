"""Fill the development database with the sample catalog."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from catalog.sample import load_sample, remove_sample

if TYPE_CHECKING:
    from argparse import ArgumentParser


class Command(BaseCommand):
    """``manage.py seed_catalog``, also ``make seed``."""

    help = "Load a small sample catalog with made-up files. Development only."

    def add_arguments(self, parser: ArgumentParser) -> None:
        """Declare the options."""
        parser.add_argument("--remove", action="store_true", help="Delete the sample instead.")

    def handle(self, *_args: object, remove: bool, **_options: object) -> None:
        """Load or delete the sample.

        Raises:
            CommandError: Outside development, where made-up files must
                never be offered to readers.
        """
        if remove:
            self.stdout.write(self.style.SUCCESS(f"{remove_sample()} works of the sample deleted."))
            return
        if not settings.DEBUG:
            msg = "The sample has made-up files: it only loads with DJANGO_DEBUG=true."
            raise CommandError(msg)
        total = load_sample(timezone.localdate())
        self.stdout.write(self.style.SUCCESS(f"{total} works in the sample catalog."))
