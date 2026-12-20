"""Tests for the settings of the server that sends the emails."""

from __future__ import annotations

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.mail import smtp_options


@pytest.fixture(autouse=True)
def _no_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start without any of the variables."""
    for name in ("HOST", "PORT", "USER", "PASSWORD", "SECURITY"):
        monkeypatch.delenv(f"SMTP_{name}", raising=False)


def test_development_uses_the_local_mailbox() -> None:
    """Nothing to configure, and nothing leaves the computer."""
    options = smtp_options(debug=True)

    assert (options["host"], options["port"]) == ("localhost", 1025)
    assert not options["use_tls"]


@pytest.mark.parametrize("host", [None, ""])
def test_production_needs_a_server(monkeypatch: pytest.MonkeyPatch, host: str | None) -> None:
    """Without one, the site would start and nobody could join."""
    if host is not None:
        monkeypatch.setenv("SMTP_HOST", host)

    with pytest.raises(ImproperlyConfigured, match="SMTP_HOST"):
        smtp_options(debug=False)


def test_production_encrypts_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """The password never travels in clear unless somebody asks for it."""
    monkeypatch.setenv("SMTP_HOST", "smtp.example.org")

    options = smtp_options(debug=False)

    assert (options["port"], options["use_tls"], options["use_ssl"]) == (587, True, False)


def test_a_misspelled_encryption_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """It must not turn into no encryption."""
    monkeypatch.setenv("SMTP_SECURITY", "tls")

    with pytest.raises(ImproperlyConfigured, match="SMTP_SECURITY"):
        smtp_options(debug=True)


def test_a_password_is_never_sent_in_clear(monkeypatch: pytest.MonkeyPatch) -> None:
    """A production copied from ``.env.example`` keeps its SMTP_SECURITY=none."""
    monkeypatch.setenv("SMTP_HOST", "smtp.example.org")
    monkeypatch.setenv("SMTP_USER", "shiva")
    monkeypatch.setenv("SMTP_SECURITY", "none")

    with pytest.raises(ImproperlyConfigured, match="SMTP_SECURITY"):
        smtp_options(debug=False)
