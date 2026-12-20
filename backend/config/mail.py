"""The server that sends the emails, read from the environment."""

from __future__ import annotations

from typing import TypedDict

from django.core.exceptions import ImproperlyConfigured

from config.env import env_int, env_str

SECURITY = frozenset({"none", "starttls", "ssl"})


class SmtpOptions(TypedDict):
    """The options of Django's SMTP backend."""

    host: str
    port: int
    username: str
    password: str
    use_tls: bool
    use_ssl: bool
    timeout: int


def smtp_options(*, debug: bool) -> SmtpOptions:
    """Read the ``SMTP_*`` variables.

    Args:
        debug: Whether this is development, where the default is the mailbox
            of ``docker-compose.yml``, which sends nothing outside.

    Returns:
        The options of the SMTP backend.

    Raises:
        ImproperlyConfigured: Production does not name its server, or the
            password would travel in clear.
    """
    host = env_str("SMTP_HOST", "localhost" if debug else "")
    if not host:
        msg = "The environment variable SMTP_HOST is required: without it, nobody can confirm their address."
        raise ImproperlyConfigured(msg)
    security = env_str("SMTP_SECURITY", "none" if debug else "starttls")
    if security not in SECURITY:
        msg = f"The environment variable SMTP_SECURITY must be one of {sorted(SECURITY)}, not {security!r}."
        raise ImproperlyConfigured(msg)
    username = env_str("SMTP_USER", "")
    if username and security == "none":
        msg = "SMTP_USER needs SMTP_SECURITY to be starttls or ssl: the password would travel in clear."
        raise ImproperlyConfigured(msg)
    return {
        "host": host,
        "port": env_int("SMTP_PORT", 1025 if debug else 587),
        "username": username,
        "password": env_str("SMTP_PASSWORD", ""),
        "use_tls": security == "starttls",
        "use_ssl": security == "ssl",
        "timeout": 10,
    }
