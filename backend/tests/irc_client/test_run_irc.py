"""Tests of the command and of what it reads from the environment."""

from __future__ import annotations

import logging
import os
import signal
from typing import TYPE_CHECKING

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import CommandError, call_command
from django.db import OperationalError, connection

from irc_client.events import Connected, Disconnected, Joined, Left, Message
from irc_client.handlers import log_event
from irc_client.management.commands.run_irc import IRC_LOCK
from irc_client.network import Network, read_networks

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

    from irc_client.client import Client
    from irc_client.events import Event

heard: list[Event] = []


def break_first(_client: Client, _event: Event) -> None:
    """Fail, as a handler with a mistake would."""
    msg = "a mistake"
    raise RuntimeError(msg)


def lose_database(_client: Client, _event: Event) -> None:
    """Fail, as a handler would without PostgreSQL."""
    raise OperationalError


def stop_when_joined(_client: Client, event: Event) -> None:
    """Send the signal of a deploy once everything works."""
    heard.append(event)
    if event == Joined("local", "#tea"):
        os.kill(os.getpid(), signal.SIGTERM)


@pytest.mark.django_db
def test_it_runs_until_it_is_told_to_stop(
    settings: Settings, network: Network, caplog: pytest.LogCaptureFixture
) -> None:
    """A handler that fails leaves the others, and the connection, alone."""
    heard.clear()
    settings.IRC_NETWORKS = [network]
    settings.IRC_HANDLERS = [f"{__name__}.break_first", f"{__name__}.stop_when_joined"]
    before = signal.getsignal(signal.SIGTERM)

    call_command("run_irc")

    assert heard == [Connected("local", "shiva"), Joined("local", "#books"), Joined("local", "#tea")]
    assert "A handler of IRC events failed." in caplog.text
    assert signal.getsignal(signal.SIGTERM) is before


@pytest.mark.django_db
def test_without_the_database_it_ends(settings: Settings, network: Network) -> None:
    """The lock is gone with it, so another process may be connecting."""
    settings.IRC_NETWORKS = [network]
    settings.IRC_HANDLERS = [f"{__name__}.lose_database"]

    with pytest.raises(OperationalError):
        call_command("run_irc")


@pytest.mark.django_db
def test_two_processes_never_connect_at_once(settings: Settings, network: Network) -> None:
    """They would fight for the nickname."""
    settings.IRC_NETWORKS = [network]
    other = connection.copy()
    try:
        with other.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s)", [IRC_LOCK])
            with pytest.raises(CommandError, match="already connected"):
                call_command("run_irc")
    finally:
        other.close()


def test_without_networks_it_says_what_to_do(settings: Settings) -> None:
    """Nothing is connected by default."""
    settings.IRC_NETWORKS = []

    with pytest.raises(CommandError, match="set IRC_NETWORKS"):
        call_command("run_irc")


def test_the_networks_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each one has its own variables."""
    for name, value in {
        "IRC_NETWORKS": "one,my-net",
        "IRC_ONE_HOST": "irc.example.org",
        "IRC_ONE_NICKNAME": "shiva",
        "IRC_MY_NET_HOST": "localhost",
        "IRC_MY_NET_PORT": "6667",
        "IRC_MY_NET_TLS": "false",
        "IRC_MY_NET_NICKNAME": "shiva-dev",
        "IRC_MY_NET_CHANNELS": "#one, #two",
    }.items():
        monkeypatch.setenv(name, value)

    assert read_networks() == [
        Network("one", "irc.example.org", "shiva"),
        Network("my-net", "localhost", "shiva-dev", ("#one", "#two"), port=6667, tls=False),
    ]


@pytest.mark.parametrize(
    ("channels", "nickname", "account", "password", "tls", "problem"),
    [
        (("books",), "shiva", "", "", True, "start with #"),
        (("#a b",), "shiva", "", "", True, "start with #"),
        ((), "2shiva", "", "", True, "cannot be a nickname"),
        ((), "shiva", "shiva", "", True, "no password"),
        ((), "shiva", "shiva", "secret", False, "could read the password"),
    ],
)
def test_a_wrong_network_is_refused(  # noqa: PLR0913 - one argument per detail
    channels: tuple[str, ...], nickname: str, account: str, password: str, *, tls: bool, problem: str
) -> None:
    """At the start, and not when the server complains."""
    with pytest.raises(ImproperlyConfigured, match=problem) as error:
        Network("local", "localhost", nickname, channels, account=account, password=password, tls=tls)
    assert "secret" not in str(error.value)


def test_a_password_is_never_shown() -> None:
    """Not even when a network ends up in a log."""
    assert "secret" not in repr(Network("local", "localhost", "shiva", password="secret"))  # noqa: S106 - made up
    assert logging.getLogger("irc.client").getEffectiveLevel() >= logging.INFO


def test_the_log_has_the_state_and_not_the_words(caplog: pytest.LogCaptureFixture) -> None:
    """What people say is theirs."""
    caplog.set_level(logging.INFO, "irc_client")
    for event in (
        Connected("local", "shiva"),
        Joined("local", "#books"),
        Left("local", "#tea", "Banned"),
        Disconnected("local", "Restarting"),
        Message("local", "#books", "ana", "A secret"),
    ):
        log_event(None, event)  # type: ignore[arg-type]  # it does not use the client

    assert caplog.messages == [
        "IRC local: connected as shiva.",
        "IRC local: in #books.",
        "IRC local: not in #tea. Banned",
        "IRC local: not connected. Restarting",
    ]
