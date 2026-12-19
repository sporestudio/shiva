"""Celery application: ingest of the catalogs, rights calculation, conversions.

Run a worker with ``celery -A config worker`` from ``backend/``. Settings are
read from Django's settings with the ``CELERY_`` prefix.
"""

from __future__ import annotations

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("shiva")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
