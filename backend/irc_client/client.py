"""The client: several networks in one loop, and one function that hears about them."""

from __future__ import annotations

import select
import threading
from typing import TYPE_CHECKING

from irc_client.connection import NetworkConnection

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from irc_client.events import Event
    from irc_client.network import Network

# How long to wait for something to read, in seconds, before looking at the clock.
POLL = 0.2


class Client:
    """Stays connected to several networks until it is told to stop.

    Everything runs in one thread: while the function that hears about the
    events works, nothing is read. Longer work belongs in a Celery task.
    """

    def __init__(self, networks: Iterable[Network], handle: Callable[[Client, Event], None]) -> None:
        """Prepare the client. Nothing is connected until ``run``.

        Args:
            networks: The networks.
            handle: Called with the client and each event, one at a time. An
                error in it stops the client.
        """
        self._connections = {network.name: NetworkConnection(network) for network in networks}
        self._handle = handle
        self._stopping = threading.Event()

    def run(self) -> None:
        """Connect, and stay until ``stop``. Then say goodbye everywhere."""
        try:
            while not self._stopping.is_set():
                for connection in self._connections.values():
                    connection.tick()
                self._tell()
                self._read()
                self._tell()
        finally:
            for connection in self._connections.values():
                connection.close()

    def stop(self) -> None:
        """Ask ``run`` to finish. It can be called from a signal or another thread."""
        self._stopping.set()

    def send(self, network: str, target: str, text: str) -> None:
        """Write to a channel or a person. Only for the thread that runs the client.

        Args:
            network: The name of the network.
            target: The channel or the nickname.
            text: The text; a long one is sent in several messages.
        """
        self._connections[network].send(target, text)

    def _read(self) -> None:
        """Wait a moment for something to read, and read it."""
        sockets = {
            connection.link: connection for connection in self._connections.values() if connection.link is not None
        }
        if not sockets:
            self._stopping.wait(POLL)
            return
        ready, _, _ = select.select(list(sockets), [], [], POLL)
        for opened in ready:
            sockets[opened].read()

    def _tell(self) -> None:
        """Hand over what happened, in order."""
        for connection in self._connections.values():
            while connection.events:
                self._handle(self, connection.events.popleft())
