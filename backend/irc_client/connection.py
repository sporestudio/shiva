"""One connection to one network, which comes back on its own.

Everything about the ``irc`` library stays in this module. What has to be
handled with care there:

- Two networks in one reactor would mix their sign-ins: each has its own.
- It writes the passwords in its debug log: the settings keep it silent.
- It fails with text that is not UTF-8, and with some broken lines.
- It lets a carriage return through, which would start another command.
"""

from __future__ import annotations

import logging
import re
import socket
import ssl
import time
from collections import deque
from typing import TYPE_CHECKING, Any

from irc.client import Reactor, ServerConnection, ServerConnectionError
from jaraco.stream.buffer import LenientDecodingLineBuffer

from irc_client.events import Connected, Disconnected, Joined, Left, Message

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from irc_client.events import Event
    from irc_client.network import Network

logger = logging.getLogger(__name__)

# In seconds.
CONNECT_TIMEOUT = 10
IO_TIMEOUT = 30
WELCOME_TIMEOUT = 60
PING_AFTER = 120
SILENCE_LIMIT = 240
FIRST_WAIT = 5
LONGEST_WAIT = 600
# A shorter connection counts as a failure: the next wait is longer.
STABLE_AFTER = 60

# Servers throw out whoever writes faster than about this.
BURST = 4
LINES_PER_SECOND = 0.5

# A line has 512 bytes, with our own address and the target in it.
TEXT_BYTES = 400
NAMES_TO_TRY = 4
GOODBYE = "Bye"

KINDS = {"pubmsg": "message", "privmsg": "message", "pubnotice": "notice", "privnotice": "notice", "action": "action"}
REFUSED = {
    "nosuchchannel",
    "toomanychannels",
    "unavailresource",
    "channelisfull",
    "inviteonlychan",
    "bannedfromchan",
    "badchannelkey",
    "badchanmask",
    "nochanmodes",  # 477, which networks use today for "you need an account"
}
TARGET = re.compile(r"[^\s,:\x00-\x1f][^\s,\x00-\x1f]*")


class NotConnectedError(Exception):
    """There is nobody to send a message to."""


class LenientConnection(ServerConnection):  # type: ignore[misc]  # the library has no types
    """A connection that also reads the text of old programs."""

    buffer_class = LenientDecodingLineBuffer


class LenientReactor(Reactor):  # type: ignore[misc]  # the library has no types
    """Makes connections of that kind."""

    connection_class = LenientConnection


class NetworkConnection:
    """Keeps us connected to a network, and in its channels.

    It never waits: its owner calls ``tick`` often, and ``read`` when there is
    something to read. What happens is left in ``events``.
    """

    def __init__(self, network: Network) -> None:
        """Prepare the connection. The first ``tick`` makes it.

        Args:
            network: The network.
        """
        self.network = network
        self.events: deque[Event] = deque()
        self._outbox: deque[Callable[[], None]] = deque()
        self._reactor = LenientReactor()
        self._server = self._reactor.server()
        self._welcomed = False
        self._names_tried = 0
        self._failures = 0
        self._reason = ""
        self._next_attempt = self._started = self._last_heard = self._last_flush = 0.0
        self._pinged = False
        self._allowance = float(BURST)

    @property
    def link(self) -> socket.socket | None:
        """The open socket, if there is one."""
        opened: socket.socket | None = self._server.socket
        return opened

    def tick(self) -> None:
        """Do what is due: connect, check that the server is there, or write."""
        now = time.monotonic()
        if not self._server.is_connected():
            if now >= self._next_attempt:
                self._connect(now)
            return
        silence = now - self._last_heard
        if not self._welcomed and now - self._started > WELCOME_TIMEOUT:
            self._drop("The server did not let us in")
        elif silence > SILENCE_LIMIT:
            self._drop("The server stopped answering")
        else:
            if silence > PING_AFTER and not self._pinged:
                self._pinged = True
                self._server.ping("still-there")
            self._flush(now)

    def read(self) -> None:
        """Read what the server sent. A server that makes no sense is dropped."""
        try:
            self._reactor.process_data([self.link])
        except ServerConnectionError:
            pass  # We hung up, and the library still wanted to answer.
        except (ValueError, LookupError, AttributeError, TypeError):
            logger.warning("IRC %s: a line could not be read.", self.network.name, exc_info=True)
            self._drop("The server sent something broken")

    def send(self, target: str, text: str) -> None:
        """Write to a channel or a person, as soon as the limit allows.

        What is still waiting when the connection is lost is not sent later.

        Args:
            target: The channel or the nickname.
            text: The text. Each line is a message, and a long one is several.

        Raises:
            NotConnectedError: We are not in the network now.
            ValueError: The target cannot be a name.
        """
        if not TARGET.fullmatch(target):
            msg = f"{target!r} is not a channel or a nickname."
            raise ValueError(msg)
        if not self._welcomed:
            msg = f"There is no connection to {self.network.name}."
            raise NotConnectedError(msg)
        for line in split_text(text):
            self._outbox.append(lambda line=line: self._server.privmsg(target, line))  # type: ignore[misc]  # bound now

    def close(self) -> None:
        """Say goodbye and hang up."""
        self._drop(GOODBYE)

    def _connect(self, now: float) -> None:
        """Try to connect, for a few seconds.

        Args:
            now: The time.
        """
        network = self.network
        # A new one each time: the library leaves things behind in the old one.
        self._reactor = LenientReactor()
        self._reactor.add_global_handler("all_events", self._receive)
        self._server = self._reactor.server()
        self._started = self._last_heard = self._last_flush = now
        self._allowance = float(BURST)
        self._welcomed = self._pinged = False
        self._names_tried = 1
        self._reason = ""
        try:
            self._server.connect(
                network.host,
                network.port,
                network.nickname,
                password=network.password or None,
                sasl_login=network.account or None,
                connect_factory=self._open_socket,
            )
        except ServerConnectionError as error:
            self._lost(str(error))

    def _open_socket(self, address: tuple[str, int]) -> socket.socket:
        """Open the socket, with a limit of time and over TLS.

        Args:
            address: The host and the port.

        Returns:
            The socket, ready to use.
        """
        opened = socket.create_connection(address, timeout=CONNECT_TIMEOUT)
        try:
            if self.network.tls:
                opened = ssl.create_default_context().wrap_socket(opened, server_hostname=address[0])
            opened.settimeout(IO_TIMEOUT)
        except OSError:
            opened.close()
            raise
        return opened

    def _drop(self, reason: str) -> None:
        """Hang up, if there is a connection.

        Args:
            reason: Why, which the server also gets.
        """
        self._reason = reason
        self._server.disconnect(reason)

    def _lost(self, reason: str) -> None:
        """Note that there is no connection, and when to try again.

        Args:
            reason: Why.
        """
        now = time.monotonic()
        if self._welcomed and now - self._started > STABLE_AFTER:
            self._failures = 0
        self._next_attempt = now + min(LONGEST_WAIT, FIRST_WAIT * 2**self._failures)
        self._failures = min(self._failures + 1, 10)
        self._welcomed = False
        self._outbox.clear()
        self.events.append(Disconnected(self.network.name, reason))

    def _flush(self, now: float) -> None:
        """Write what is waiting, without going over the limit.

        Args:
            now: The time.
        """
        self._allowance = min(BURST, self._allowance + (now - self._last_flush) * LINES_PER_SECOND)
        self._last_flush = now
        while self._outbox and self._allowance >= 1:
            self._allowance -= 1
            self._outbox.popleft()()

    def _receive(self, _connection: object, event: Any) -> None:  # noqa: ANN401 - the library has no types
        """Turn an event of the library into ours.

        Args:
            event: The event.
        """
        name = self.network.name
        if event.type == "disconnect":
            self._lost(self._reason or event.arguments[0])
        elif not self._server.is_connected():
            pass  # What was left to read after hanging up.
        elif event.type == "all_raw_messages":
            self._last_heard = time.monotonic()
            self._pinged = False
        elif event.type == "error":
            self._reason = event.target or ""
        elif not self._welcomed:
            self._receive_while_joining(event)
        elif event.type in KINDS:
            channel = event.target if event.target[:1] in "#&+!" else ""
            nickname = event.source.nick if event.source else ""
            self.events.append(Message(name, channel, nickname, event.arguments[0], KINDS[event.type]))  # type: ignore[arg-type]  # one of the three
        elif event.type == "join" and event.source.nick == self._server.get_nickname():
            self.events.append(Joined(name, event.target))
        elif event.type == "kick" and event.arguments[0] == self._server.get_nickname():
            self.events.append(Left(name, event.target, " ".join(event.arguments[1:])))
        elif event.type in REFUSED and event.arguments[0] in self.network.channels:
            self.events.append(Left(name, event.arguments[0], " ".join(event.arguments[1:])))

    def _receive_while_joining(self, event: Any) -> None:  # noqa: ANN401 - the library has no types
        """Follow the sign-in, until the server welcomes us.

        Args:
            event: The event of the library.
        """
        if event.type == "welcome":
            self._welcomed = True
            self.events.append(Connected(self.network.name, self._server.get_nickname()))
            for channel in self.network.channels:
                self._outbox.append(lambda channel=channel: self._server.join(channel))  # type: ignore[misc]  # bound now
        elif event.type in {"nicknameinuse", "unavailresource"} and self._names_tried < NAMES_TO_TRY:
            self._server.nick(self.network.nickname + "_" * self._names_tried)
            self._names_tried += 1
        elif event.type in {"nicknameinuse", "unavailresource", "erroneusnickname"}:
            self._drop("The server does not accept our nickname")
        elif event.type == "login_failed":
            # Insisting with a wrong password gets an address banned.
            self._failures = 10
            self._drop("The server does not accept our account")


def split_text(text: str) -> Iterator[str]:
    """Cut a text into what fits in a message.

    Args:
        text: The text, with any number of lines.

    Yields:
        Each piece, cut between words when it can be.
    """
    # 0 and 1 have a meaning in the protocol: 1 starts a command between programs.
    for line in text.replace("\x00", "").replace("\x01", "").splitlines():
        rest = line.strip()
        while rest:
            piece = rest.encode()[:TEXT_BYTES].decode(errors="ignore")
            if len(piece) < len(rest) and " " in piece:
                piece = piece[: piece.rindex(" ")]
            yield piece
            rest = rest[len(piece) :].lstrip()
