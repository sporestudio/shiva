"""Stay connected to IRC. A process of its own: neither a web request nor a task."""

from __future__ import annotations

import logging
import signal
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import InterfaceError, OperationalError
from django.utils.module_loading import import_string

from ingest.services import AlreadyRunningError, only_one
from irc_client.client import Client

if TYPE_CHECKING:
    from irc_client.events import Event

logger = logging.getLogger(__name__)

IRC_LOCK = 1988  # any number that no other lock uses


class Command(BaseCommand):
    """``manage.py run_irc``, also ``make irc``."""

    help = "Connect to the networks in IRC_NETWORKS, and stay until it is stopped."

    def handle(self, *_args: object, **_options: object) -> None:
        """Run the client until SIGTERM or Ctrl+C.

        Raises:
            CommandError: There is no network, or another process is at it.
        """
        if not settings.IRC_NETWORKS:
            msg = "There is no network to connect to: set IRC_NETWORKS (see .env.example)."
            raise CommandError(msg)
        handlers = [import_string(path) for path in settings.IRC_HANDLERS]

        def tell(client: Client, event: Event) -> None:
            for handler in handlers:
                try:
                    handler(client, event)
                except (OperationalError, InterfaceError):
                    raise  # Without the database the lock is gone too: the platform starts the process again.
                except Exception:
                    logger.exception("A handler of IRC events failed.")

        client = Client(settings.IRC_NETWORKS, tell)
        before = {number: signal.signal(number, lambda *_: client.stop()) for number in (signal.SIGTERM, signal.SIGINT)}
        try:
            with only_one(IRC_LOCK):
                client.run()
        except AlreadyRunningError as error:
            msg = "Another process is already connected to IRC."
            raise CommandError(msg) from error
        finally:
            for number, handler in before.items():
                signal.signal(number, handler)
