"""Tests of the environment readers used by the settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.env import env_bool, env_int, env_list, env_str, load_dotenv

if TYPE_CHECKING:
    from pathlib import Path


def test_env_str_returns_value_or_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """A set variable wins over the default; an unset one falls back to it."""
    monkeypatch.setenv("SHIVA_TEST", "value")
    monkeypatch.delenv("SHIVA_MISSING", raising=False)

    assert env_str("SHIVA_TEST", "default") == "value"
    assert env_str("SHIVA_MISSING", "default") == "default"


def test_env_str_without_default_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    """A variable with no default must be set."""
    monkeypatch.delenv("SHIVA_MISSING", raising=False)

    with pytest.raises(ImproperlyConfigured, match="SHIVA_MISSING"):
        env_str("SHIVA_MISSING")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("true", True), ("1", True), (" Yes ", True), ("false", False), ("0", False), ("", False)],
)
def test_env_bool_parses_common_spellings(monkeypatch: pytest.MonkeyPatch, raw: str, *, expected: bool) -> None:
    """Usual boolean spellings are accepted, ignoring case and spaces."""
    monkeypatch.setenv("SHIVA_FLAG", raw)

    assert env_bool("SHIVA_FLAG", default=not expected) is expected


def test_env_bool_uses_default_and_rejects_garbage(monkeypatch: pytest.MonkeyPatch) -> None:
    """An unset flag takes the default; an unknown value is an error."""
    monkeypatch.delenv("SHIVA_FLAG", raising=False)
    assert env_bool("SHIVA_FLAG", default=True) is True

    monkeypatch.setenv("SHIVA_FLAG", "maybe")
    with pytest.raises(ImproperlyConfigured, match="boolean"):
        env_bool("SHIVA_FLAG", default=True)


def test_env_int_parses_and_rejects(monkeypatch: pytest.MonkeyPatch) -> None:
    """Integers are parsed; anything else is an error; unset uses the default."""
    monkeypatch.delenv("SHIVA_PORT", raising=False)
    assert env_int("SHIVA_PORT", 5432) == 5432

    monkeypatch.setenv("SHIVA_PORT", "6543")
    assert env_int("SHIVA_PORT", 5432) == 6543

    monkeypatch.setenv("SHIVA_PORT", "five")
    with pytest.raises(ImproperlyConfigured, match="integer"):
        env_int("SHIVA_PORT", 5432)


def test_env_list_splits_and_drops_blanks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Items are comma-separated, stripped, and empty items are dropped."""
    monkeypatch.delenv("SHIVA_HOSTS", raising=False)
    assert env_list("SHIVA_HOSTS", ["localhost"]) == ["localhost"]

    monkeypatch.setenv("SHIVA_HOSTS", " a.com, ,b.com ,")
    assert env_list("SHIVA_HOSTS", []) == ["a.com", "b.com"]


def test_load_dotenv_sets_missing_variables_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The file fills unset variables, skips comments, and never overrides."""
    monkeypatch.delenv("SHIVA_NEW", raising=False)
    monkeypatch.setenv("SHIVA_SET", "from-environment")
    dotenv = tmp_path / ".env"
    dotenv.write_text("# comment\n\nSHIVA_NEW = from-file\nSHIVA_SET=from-file\nnot a pair\n", encoding="utf-8")

    load_dotenv(dotenv)

    assert env_str("SHIVA_NEW") == "from-file"
    assert env_str("SHIVA_SET") == "from-environment"


def test_load_dotenv_ignores_missing_file(tmp_path: Path) -> None:
    """A missing file is not an error: production has no .env."""
    load_dotenv(tmp_path / "absent.env")
