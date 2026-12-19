"""App configuration for ingest."""

from django.apps import AppConfig


class IngestConfig(AppConfig):
    """Connectors to the legal sources and their sync tasks."""

    name = "ingest"
