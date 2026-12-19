"""Enable pg_trgm before the first index that needs it."""

from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Written by hand: makemigrations does not add extensions."""

    initial = True

    dependencies = []

    operations = [TrigramExtension()]
