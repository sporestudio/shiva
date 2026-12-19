"""Extra fields of the sign-up, for allauth's ``ACCOUNT_SIGNUP_FORM_CLASS``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django import forms
from django.utils import timezone

if TYPE_CHECKING:
    from django.http import HttpRequest

    from accounts.models import User


class SignupForm(forms.Form):
    """Require the terms, and keep the moment they were accepted."""

    terms = forms.BooleanField(error_messages={"required": "Accept the terms and the privacy policy to join."})

    def signup(self, request: HttpRequest, user: User) -> None:  # noqa: ARG002 - allauth calls it with both
        """Finish the sign-up. Called by allauth with the saved user.

        Args:
            request: The sign-up request.
            user: The new reader.
        """
        user.terms_accepted_at = timezone.now()
        user.save(update_fields=["terms_accepted_at"])
