"""What happens on IRC, in the words of the backend and not of the library."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Connected:
    """The network let us in. The channels come next."""

    network: str
    nickname: str


@dataclass(frozen=True)
class Disconnected:
    """The connection is gone, or could not be made. It is tried again."""

    network: str
    reason: str


@dataclass(frozen=True)
class Joined:
    """We are in a channel."""

    network: str
    channel: str


@dataclass(frozen=True)
class Left:
    """We are not in a channel: it refused us, or somebody threw us out.

    It is not tried again until the next connection.
    """

    network: str
    channel: str
    reason: str


@dataclass(frozen=True)
class Message:
    """Somebody wrote in a channel, or only to us.

    Attributes:
        network: The network.
        channel: The channel, or an empty string when it is only for us.
        nickname: Who wrote it. Anybody can take any name that is free.
        text: What it says. Written by a stranger: never trust it.
        kind: Programs must never answer a ``notice``, so that two of them
            cannot keep talking to each other. An ``action`` is ``/me``.
    """

    network: str
    channel: str
    nickname: str
    text: str
    kind: Literal["message", "notice", "action"] = "message"


type Event = Connected | Disconnected | Joined | Left | Message
