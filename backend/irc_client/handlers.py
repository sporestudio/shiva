"""What the backend does with the events. The list is ``IRC_HANDLERS`` in the settings.

A handler is a function that gets the client and an event. Another app adds its
own in a ``handlers`` module, without touching this one.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from irc_client.events import Connected, Disconnected, Joined, Left

if TYPE_CHECKING:
    from irc_client.client import Client
    from irc_client.events import Event

logger = logging.getLogger(__name__)


def log_event(_client: Client, event: Event) -> None:
    """Log the state of the connections. Never what people say, which is theirs.

    Args:
        event: The event.
    """
    match event:
        case Connected(network, nickname):
            logger.info("IRC %s: connected as %s.", network, nickname)
        case Disconnected(network, reason):
            logger.warning("IRC %s: not connected. %s", network, reason)
        case Joined(network, channel):
            logger.info("IRC %s: in %s.", network, channel)
        case Left(network, channel, reason):
            logger.warning("IRC %s: not in %s. %s", network, channel, reason)
        case _:
            pass
