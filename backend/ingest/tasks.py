"""Celery tasks of the ingest. The schedule is in the settings."""

from __future__ import annotations

import logging

from celery import shared_task
from django.conf import settings

from ingest import services
from ingest.records import SourceError

logger = logging.getLogger(__name__)


@shared_task(
    autoretry_for=(SourceError,), retry_backoff=600, retry_backoff_max=3600, max_retries=3, time_limit=6 * 60 * 60
)
def ingest_gutenberg() -> dict[str, int]:
    """Bring Project Gutenberg up to date, and copy some more books.

    Returns:
        What was done, in numbers; nothing when another run is at it.
    """
    try:
        return services.ingest_gutenberg(settings.INGEST_FILES_PER_RUN)
    except services.AlreadyRunningError:
        logger.info("Project Gutenberg is already being read.")
        return {}


@shared_task(
    autoretry_for=(SourceError,), retry_backoff=600, retry_backoff_max=3600, max_retries=3, time_limit=2 * 60 * 60
)
def recheck_files() -> dict[str, int]:
    """Check again the files that were checked longest ago.

    Returns:
        What was done, in numbers; nothing when another run is at it.
    """
    try:
        return services.recheck_files(settings.RECHECK_FILES_PER_RUN)
    except services.AlreadyRunningError:
        logger.info("Another process is fetching or checking files.")
        return {}
