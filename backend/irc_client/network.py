"""Which networks to connect to, as the environment says."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from django.core.exceptions import ImproperlyConfigured

from config.env import env_bool, env_int, env_list, env_str

CHANNEL = re.compile(r"[#&+!][^\s,:\x00\x07]{1,199}")
NICKNAME = re.compile(r"[A-Za-z\[\]\\`_^{|}][\w\-\[\]\\`^{|}]{0,29}", re.ASCII)


@dataclass(frozen=True)
class Network:
    """A server, and who we are there.

    Attributes:
        name: How the rest of the backend calls it.
        host: The address of the server.
        port: Its port; 6697 is the usual one with TLS.
        tls: Whether to encrypt the connection and check the certificate.
        nickname: Our name. With ``_`` after it when somebody else has it.
        channels: The channels to join.
        account: The account of the network to sign in to, with SASL.
        password: Of the account, or of the server when there is no account.
    """

    name: str
    host: str
    nickname: str
    channels: tuple[str, ...] = ()
    port: int = 6697
    tls: bool = True
    account: str = ""
    password: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        """Refuse what a server would misread.

        Raises:
            ImproperlyConfigured: Something is wrong.
        """
        wrong = [channel for channel in self.channels if not CHANNEL.fullmatch(channel)]
        problem = ""
        if wrong:
            problem = f"{', '.join(wrong)} cannot be the name of a channel: they start with #"
        elif not NICKNAME.fullmatch(self.nickname):
            problem = f"{self.nickname!r} cannot be a nickname"
        elif self.account and not self.password:
            problem = "the account has no password"
        elif self.password and not self.tls:
            problem = "without TLS, anybody on the way could read the password"
        if problem:
            msg = f"IRC network {self.name}: {problem}."
            raise ImproperlyConfigured(msg)


def read_networks() -> list[Network]:
    """Read the networks listed in ``IRC_NETWORKS``.

    Returns:
        The networks. The details of ``libera`` are in ``IRC_LIBERA_HOST``,
        ``IRC_LIBERA_CHANNELS`` and so on.
    """
    networks = []
    for name in env_list("IRC_NETWORKS", []):
        prefix = f"IRC_{name.upper().replace('-', '_')}"
        networks.append(
            Network(
                name=name,
                host=env_str(f"{prefix}_HOST"),
                port=env_int(f"{prefix}_PORT", 6697),
                tls=env_bool(f"{prefix}_TLS", default=True),
                nickname=env_str(f"{prefix}_NICKNAME"),
                channels=tuple(env_list(f"{prefix}_CHANNELS", [])),
                account=env_str(f"{prefix}_ACCOUNT", ""),
                password=env_str(f"{prefix}_PASSWORD", ""),
            )
        )
    return networks
