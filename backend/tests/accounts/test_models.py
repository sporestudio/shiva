"""Tests of the email-based user model."""

from __future__ import annotations

import pytest

from accounts.models import User


@pytest.mark.django_db
def test_create_user_normalises_email_and_hashes_password() -> None:
    """Users are identified by email; the password is stored hashed."""
    user = User.objects.create_user("reader@EXAMPLE.org", "a-long-password")

    assert user.email == "reader@example.org"
    assert str(user) == "reader@example.org"
    assert user.check_password("a-long-password")
    assert not user.is_staff


@pytest.mark.django_db
def test_create_superuser_sets_admin_flags() -> None:
    """Superusers can use the admin site."""
    admin = User.objects.create_superuser("admin@example.org", "a-long-password")

    assert admin.is_staff
    assert admin.is_superuser


def test_create_user_requires_email() -> None:
    """An empty email is rejected before touching the database."""
    with pytest.raises(ValueError, match="email"):
        User.objects.create_user("", "a-long-password")
