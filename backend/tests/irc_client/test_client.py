"""Tests of the client against a server on this machine."""

from __future__ import annotations

import shutil
import socket
import ssl
import subprocess
import threading
import time
from collections import deque
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from irc_client import connection
from irc_client.connection import NotConnectedError, split_text
from irc_client.events import Connected, Disconnected, Joined, Left, Message
from irc_client.network import Network

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from irc.server import IRCServer

    from irc_client.client import Client
    from irc_client.events import Event
    from tests.irc_client.conftest import Running

    type Start = Callable[..., Running]

WELCOME = b":server 001 shiva :Welcome\r\n"


class Scripted:
    """A server that says exactly what a test wants, to one client after another."""

    def __init__(self) -> None:
        """Listen on a free port."""
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.listener.settimeout(10)
        self.heard: deque[str] = deque()
        self.peer: socket.socket | None = None

    def network(self) -> Network:
        """Describe it."""
        return Network("local", "127.0.0.1", "shiva", ("#books",), port=self.listener.getsockname()[1], tls=False)

    def accept(self) -> None:
        """Wait for the client."""
        if self.peer:
            self.peer.close()
        self.peer, _ = self.listener.accept()
        self.peer.settimeout(10)

    def say(self, lines: bytes) -> None:
        """Send something."""
        assert self.peer
        self.peer.sendall(lines)

    def expect(self, text: str) -> str:
        """Read until the client says something."""
        assert self.peer
        while True:
            while self.heard:
                line = self.heard.popleft()
                if text in line:
                    return line
            data = self.peer.recv(4096)
            assert data, f"the client hung up before {text!r}"
            self.heard.extend(data.decode().splitlines())


@pytest.fixture
def scripted() -> Iterator[Scripted]:
    """Run a server that follows a script."""
    server = Scripted()
    yield server
    if server.peer:
        server.peer.close()
    server.listener.close()


def test_two_clients_talk_in_a_channel_and_in_private(start: Start, network: Network) -> None:
    """The whole way, with the real library on both sides."""

    def answer(client: Client, event: Event) -> None:
        if isinstance(event, Message) and event.channel:
            client.send(event.network, event.channel, f"Hello, {event.nickname}")
            client.send(event.network, event.nickname, "Only for you\nand twice")

    first = start(network, react=answer)
    assert [event.channel for event in first.wait(Joined, 2)] == ["#books", "#tea"]
    second = start(
        replace(network, name="other", nickname="reader"),
        react=lambda client, event: (
            client.send("other", "#books", "Is anybody there? ñ") if event == Joined("other", "#books") else None
        ),
    )

    assert first.wait(Message) == [Message("local", "#books", "reader", "Is anybody there? ñ")]
    assert second.wait(Message, 3) == [
        Message("other", "#books", "shiva", "Hello, reader"),
        Message("other", "", "shiva", "Only for you"),
        Message("other", "", "shiva", "and twice"),
    ]


def test_one_client_is_in_several_networks(start: Start, server: IRCServer, network: Network) -> None:
    """One that does not answer leaves the others alone."""
    with socket.create_server(("127.0.0.1", 0)) as closed:
        port = closed.getsockname()[1]
    running = start(replace(network, name="down", port=port), network)

    assert running.wait(Connected) == [Connected("local", "shiva")]
    assert running.wait(Disconnected, 2)[0].network == "down"

    running.stop()
    limit = time.monotonic() + 5
    while server.clients and time.monotonic() < limit:
        time.sleep(0.01)
    assert not server.clients


def test_a_taken_nickname_gets_a_tail(start: Start, network: Network) -> None:
    """Somebody else may be using it, such as our own connection that has not expired."""
    start(network).wait(Connected)

    assert start(network).wait(Connected) == [Connected("local", "shiva_")]


def test_it_comes_back_after_losing_the_connection(start: Start, scripted: Scripted) -> None:
    """And joins its channels again."""
    running = start(scripted.network())
    for _ in range(2):
        scripted.accept()
        scripted.say(WELCOME)
        scripted.expect("JOIN #books")
        scripted.say(b"ERROR :Closing link: restarting\r\n")
        assert scripted.peer
        scripted.peer.close()

    assert [event.reason for event in running.wait(Disconnected, 2)] == ["Closing link: restarting"] * 2


def test_the_waits_grow_up_to_a_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """A server that is down is not hammered."""
    monkeypatch.setattr(connection, "FIRST_WAIT", 5)
    clock = [1000.0]
    monkeypatch.setattr("irc_client.connection.time.monotonic", lambda: clock[0])
    with socket.create_server(("127.0.0.1", 0)) as closed:
        port = closed.getsockname()[1]
    tried = connection.NetworkConnection(Network("down", "127.0.0.1", "shiva", port=port, tls=False))
    waits = []
    for _ in range(9):
        before = clock[0]
        while not tried.events:
            tried.tick()
            clock[0] += 0 if tried.events else 5
        tried.events.clear()
        waits.append(clock[0] - before)

    assert waits == [0, 5, 10, 20, 40, 80, 160, 320, 600]


def test_what_happens_in_a_channel_is_told(start: Start, scripted: Scripted) -> None:
    """Refusals, kicks, notices and actions. The rest is left out, and old encodings can be read."""
    running = start(scripted.network())
    scripted.accept()
    scripted.say(b":server NOTICE * :Looking up your host\r\n" + WELCOME)
    scripted.expect("JOIN #books")
    scripted.say(
        b":server 474 shiva #books :Cannot join channel (+b)\r\n"
        b":shiva!u@h JOIN #books\r\n"
        b":ana!u@h JOIN #books\r\n"
        b":ana!u@h NOTICE #books :A notice\r\n"
        b":ana!u@h PRIVMSG #books :\x01ACTION waves\x01\r\n"
        b":ana!u@h PRIVMSG shiva :\x01VERSION\x01\r\n"
        b":ana!u@h PRIVMSG shiva :Ol\xe9\r\n"
        b":ana!u@h KICK #books luis :Not you\r\n"
        b":ana!u@h KICK #books shiva :Out\r\n"
        b"PING :are-you-there\r\n"
    )
    scripted.expect("PONG are-you-there")

    running.wait(Left, 2)
    assert running.events == [
        Connected("local", "shiva"),
        Left("local", "#books", "Cannot join channel (+b)"),
        Joined("local", "#books"),
        Message("local", "#books", "ana", "A notice", "notice"),
        Message("local", "#books", "ana", "waves", "action"),
        Message("local", "", "ana", "Olé"),
        Left("local", "#books", "Out"),
    ]


def test_a_broken_line_only_costs_the_connection(start: Start, scripted: Scripted) -> None:
    """The library fails with some of them, and the process has to survive."""
    running = start(scripted.network())
    scripted.accept()
    scripted.say(WELCOME + b":ana!u@h PRIVMSG\r\n")
    assert running.wait(Disconnected)[0].reason == "The server sent something broken"

    scripted.accept()
    scripted.say(WELCOME)
    running.wait(Connected, 2)


def test_a_silent_server_is_asked_and_then_left(
    start: Start, scripted: Scripted, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A connection can die without anybody saying so."""
    monkeypatch.setattr(connection, "PING_AFTER", 0.2)
    monkeypatch.setattr(connection, "SILENCE_LIMIT", 1)
    running = start(scripted.network())
    scripted.accept()
    scripted.say(WELCOME)

    scripted.expect("PING still-there")
    assert running.wait(Disconnected)[0].reason == "The server stopped answering"


def test_a_server_that_never_lets_us_in_is_left(
    start: Start, scripted: Scripted, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The welcome has a limit of its own."""
    monkeypatch.setattr(connection, "WELCOME_TIMEOUT", 0.2)

    assert start(scripted.network()).wait(Disconnected)[0].reason == "The server did not let us in"


def test_nicknames_run_out(start: Start, scripted: Scripted) -> None:
    """After a few, the problem is another one."""
    running = start(scripted.network())
    scripted.accept()
    for taken in ("shiva", "shiva_", "shiva__", "shiva___"):
        scripted.expect(f"NICK {taken}")
        scripted.say(f":server 433 * {taken} :Nickname is already in use\r\n".encode())

    assert running.wait(Disconnected)[0].reason == "The server does not accept our nickname"


def test_the_account_is_used_to_sign_in(start: Start, scripted: Scripted, caplog: pytest.LogCaptureFixture) -> None:
    """With SASL, before entering, and a wrong password is not tried again soon."""
    running = start(signed(scripted))
    scripted.accept()
    scripted.expect("CAP LS")
    scripted.say(b":server CAP * LS :sasl\r\n")
    scripted.expect("CAP REQ sasl")
    scripted.say(b":server CAP * ACK :sasl\r\n")
    scripted.expect("AUTHENTICATE PLAIN")
    scripted.say(b"AUTHENTICATE +\r\n")
    scripted.expect("AUTHENTICATE AHNoaXZhAHNlY3JldA==")
    scripted.say(b":server 904 * :SASL authentication failed\r\n")

    assert running.wait(Disconnected)[0].reason == "The server does not accept our account"
    scripted.listener.settimeout(0.5)
    with pytest.raises(TimeoutError):
        scripted.listener.accept()
    assert "AHNoaXZhAHNlY3JldA" not in caplog.text


def signed(scripted: Scripted) -> Network:
    """Describe the server with an account. Only a test may do it without TLS."""
    network = scripted.network()
    object.__setattr__(network, "account", "shiva")
    object.__setattr__(network, "password", "secret")
    return network


def test_messages_are_written_slowly(start: Start, scripted: Scripted, monkeypatch: pytest.MonkeyPatch) -> None:
    """Four at once, and then one every two seconds."""
    monkeypatch.setattr(connection, "LINES_PER_SECOND", 0.5)
    running = start(
        replace(scripted.network(), channels=()),
        react=lambda client, event: (
            client.send("local", "ana", "\n".join("123456")) if isinstance(event, Connected) else None
        ),
    )
    scripted.accept()
    scripted.say(WELCOME)
    scripted.expect("PRIVMSG ana :4")
    assert scripted.peer
    scripted.peer.settimeout(0.5)
    with pytest.raises(TimeoutError):
        scripted.expect("PRIVMSG ana :5")
    scripted.peer.settimeout(5)
    scripted.expect("PRIVMSG ana :5")
    running.stop()
    scripted.expect("QUIT :Bye")


def test_only_a_name_can_get_a_message() -> None:
    """And only with a connection."""
    closed = connection.NetworkConnection(Network("local", "127.0.0.1", "shiva"))

    for target in ("", "#a b", "#a,#b", ":ana", "ana\r\nQUIT"):
        with pytest.raises(ValueError, match="is not a channel"):
            closed.send(target, "Hello")
    with pytest.raises(NotConnectedError):
        closed.send("#books", "Hello")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("One\r\nQUIT\rTwo\n\n", ["One", "QUIT", "Two"]),
        ("\x01DCC\x01 a\x00b", ["DCC ab"]),
        ("  ", []),
        ("a" * 900, ["a" * 400, "a" * 400, "a" * 100]),
        ("ñ" * 300, ["ñ" * 200, "ñ" * 100]),
        ("word " * 100, [("word " * 80)[:-1], ("word " * 20)[:-1]]),
    ],
)
def test_texts_are_cut_into_messages(text: str, expected: list[str]) -> None:
    """Every line is a message, so nothing in a text can start a command."""
    assert list(split_text(text)) == expected


def test_the_certificate_of_the_server_is_checked(
    start: Start, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With TLS, only the server we asked for is trusted."""
    openssl = shutil.which("openssl")
    assert openssl
    key, certificate = tmp_path / "key", tmp_path / "certificate"
    command = "req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 2 -subj /CN=localhost"
    subprocess.run(  # noqa: S603 - a fixed command
        [openssl, *command.split(), "-addext", "subjectAltName=DNS:localhost", "-keyout", key, "-out", certificate],
        check=True,
        capture_output=True,
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate, key)
    listener = socket.create_server(("127.0.0.1", 0))

    def serve() -> None:
        while True:
            try:
                peer, _ = listener.accept()
            except OSError:
                return
            try:
                with context.wrap_socket(peer, server_side=True) as secure:
                    secure.sendall(WELCOME)
                    while secure.recv(1024):
                        pass
            except OSError:
                continue

    threading.Thread(target=serve, daemon=True).start()
    network = Network("local", "localhost", "shiva", port=listener.getsockname()[1])

    assert "CERTIFICATE_VERIFY_FAILED" in start(network).wait(Disconnected)[0].reason
    monkeypatch.setenv("SSL_CERT_FILE", str(certificate))
    start(network).wait(Connected)
    listener.close()
