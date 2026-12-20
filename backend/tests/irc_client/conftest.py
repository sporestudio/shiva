"""A real IRC server on this machine, and a client to look at it. Never a real network."""

from __future__ import annotations

import threading
import time
from typing import TYPE_CHECKING

import pytest
from irc.server import IRCClient, IRCServer

from irc_client import connection
from irc_client.client import Client
from irc_client.network import Network

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from irc_client.events import Event


class Running:
    """A client in its own thread, with everything it heard."""

    def __init__(self, *networks: Network, react: Callable[[Client, Event], None] | None = None) -> None:
        """Start it."""
        self.events: list[Event] = []
        self.react = react
        self.client = Client(networks, self.hear)
        self.thread = threading.Thread(target=self.client.run, daemon=True)
        self.thread.start()

    def hear(self, client: Client, event: Event) -> None:
        """Keep the event."""
        self.events.append(event)
        if self.react:
            self.react(client, event)

    def wait[Kind](self, kind: type[Kind], count: int = 1) -> list[Kind]:
        """Wait for some events of a kind."""

        def found() -> list[Kind]:
            return [event for event in list(self.events) if isinstance(event, kind)]

        limit = time.monotonic() + 10
        while len(found()) < count:
            assert time.monotonic() < limit, self.events
            time.sleep(0.01)
        return found()

    def stop(self) -> None:
        """Stop it, and wait until it has said goodbye."""
        self.client.stop()
        self.thread.join(timeout=10)
        assert not self.thread.is_alive()


@pytest.fixture(autouse=True)
def short_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Try again at once, and write without a limit."""
    monkeypatch.setattr(connection, "FIRST_WAIT", 0.05)
    monkeypatch.setattr(connection, "LINES_PER_SECOND", 1000)


@pytest.fixture
def start() -> Iterator[Callable[..., Running]]:
    """Start clients that are stopped after the test."""
    running: list[Running] = []

    def start_one(*networks: Network, **options: Callable[[Client, Event], None]) -> Running:
        running.append(Running(*networks, **options))
        return running[-1]

    yield start_one
    for one in running:
        one.stop()


@pytest.fixture
def server() -> Iterator[IRCServer]:
    """Run an IRC server on a free port."""
    with IRCServer(("127.0.0.1", 0), IRCClient) as running:
        threading.Thread(target=running.serve_forever, args=(0.05,), daemon=True).start()
        yield running
        running.shutdown()


@pytest.fixture
def network(server: IRCServer) -> Network:
    """Describe that server."""
    return Network("local", "127.0.0.1", "shiva", ("#books", "#tea"), port=server.server_address[1], tls=False)
