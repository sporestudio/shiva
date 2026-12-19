"""Typed readers for the environment variables that configure the backend.

Settings come from the environment (twelve-factor), never from values written
in the code. Each reader returns a typed value or the given default, and
fails loudly when a variable is present but malformed.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from django.core.exceptions import ImproperlyConfigured

if TYPE_CHECKING:
    from pathlib import Path

TRUE_VALUES = frozenset({"1", "true", "yes", "on"})
FALSE_VALUES = frozenset({"0", "false", "no", "off", ""})


def load_dotenv(path: Path) -> None:
    """Load ``KEY=VALUE`` lines from a local ``.env`` file into the environment.

    Only for development: in containers the environment is set by Docker
    Compose or the platform. Variables that are already set win, so the real
    environment can always override the file. Blank lines and ``#`` comments
    are skipped; values are taken literally (no quotes or interpolation).

    Args:
        path: The file to read. A missing file is not an error.
    """
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def env_str(name: str, default: str | None = None) -> str:
    """Read a string variable.

    Args:
        name: The variable name.
        default: The value used when the variable is not set. None makes the
            variable required.

    Returns:
        The value of the variable, or ``default``.

    Raises:
        ImproperlyConfigured: The variable is required and not set.
    """
    value = os.environ.get(name, default)
    if value is None:
        msg = f"The environment variable {name} is required."
        raise ImproperlyConfigured(msg)
    return value


def env_bool(name: str, *, default: bool) -> bool:
    """Read a boolean variable such as ``DEBUG=true``.

    Args:
        name: The variable name.
        default: The value used when the variable is not set.

    Returns:
        The parsed boolean.

    Raises:
        ImproperlyConfigured: The value is not a recognised boolean.
    """
    raw = os.environ.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in TRUE_VALUES:
        return True
    if value in FALSE_VALUES:
        return False
    msg = f"The environment variable {name} must be a boolean, not {raw!r}."
    raise ImproperlyConfigured(msg)


def env_int(name: str, default: int) -> int:
    """Read an integer variable such as a port.

    Args:
        name: The variable name.
        default: The value used when the variable is not set.

    Returns:
        The parsed integer.

    Raises:
        ImproperlyConfigured: The value is not an integer.
    """
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        msg = f"The environment variable {name} must be an integer, not {raw!r}."
        raise ImproperlyConfigured(msg) from exc


def env_list(name: str, default: list[str]) -> list[str]:
    """Read a comma-separated list, such as ``ALLOWED_HOSTS=a.com,b.com``.

    Args:
        name: The variable name.
        default: The value used when the variable is not set.

    Returns:
        The non-empty items, stripped of surrounding spaces.
    """
    raw = os.environ.get(name)
    if raw is None:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]
