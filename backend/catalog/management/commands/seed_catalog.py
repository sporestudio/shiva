"""Fill the development database with the sample catalog."""

from __future__ import annotations

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from catalog.sample import load_sample


class Command(BaseCommand):
    """``manage.py seed_catalog``, also ``make seed``."""

    help = "Load a small sample catalog with made-up files. Development only."

    def handle(self, *_args: object, **_options: object) -> None:
        """Load the sample.

        Raises:
            CommandError: Outside development, where made-up files must
                never be offered to readers.
        """
        if not settings.DEBUG:
            msg = "The sample has made-up files: it only loads with DJANGO_DEBUG=true."
            raise CommandError(msg)
        total = load_sample(timezone.localdate())
        self.stdout.write(self.style.SUCCESS(f"{total} works in the sample catalog."))
