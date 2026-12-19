"""User model: people sign in with their email address, there is no username."""

from __future__ import annotations

from typing import Any, ClassVar

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from catalog.models import FileFormat


class UserManager(BaseUserManager["User"]):
    """Create users identified by email instead of username."""

    use_in_migrations = True

    def create_user(self, email: str, password: str | None = None, **extra_fields: Any) -> User:  # noqa: ANN401 - Django passes arbitrary model fields
        """Create and save a regular user.

        Args:
            email: The sign-in address; it is normalised before saving.
            password: The raw password, or None for an unusable password.
            **extra_fields: Other model fields.

        Returns:
            The saved user.

        Raises:
            ValueError: ``email`` is empty.
        """
        if not email:
            msg = "Users must have an email address."
            raise ValueError(msg)
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra_fields: Any) -> User:  # noqa: ANN401 - Django passes arbitrary model fields
        """Create and save a superuser, for the admin site.

        Args:
            email: The sign-in address.
            password: The raw password.
            **extra_fields: Other model fields.

        Returns:
            The saved superuser.
        """
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """A reader with an account. Accounts are optional: downloads need none."""

    username = None  # type: ignore[assignment]  # removed on purpose: email is the identifier
    email = models.EmailField("email address", unique=True)
    preferred_format = models.CharField(max_length=10, choices=FileFormat, default=FileFormat.EPUB)
    book_language = models.CharField(max_length=3, blank=True, help_text="Language code. Empty means any language.")
    email_alerts = models.BooleanField(default=True, help_text="Only when a book the reader follows becomes free.")
    terms_accepted_at = models.DateTimeField(null=True, blank=True, editable=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    objects: ClassVar[UserManager] = UserManager()

    def __str__(self) -> str:
        """Return the email address, which identifies the user."""
        return self.email
