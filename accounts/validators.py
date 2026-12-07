# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _, ngettext


class ComplexityValidator:
    """
    Validate that the password contains at least one uppercase letter,
    one lowercase letter, one digit, and one special character (RA-02).
    """

    def validate(self, password, user=None):
        errors = []
        if not re.search(r"[A-Z]", password):
            errors.append(
                _("The password must contain at least one uppercase letter.")
            )
        if not re.search(r"[a-z]", password):
            errors.append(
                _("The password must contain at least one lowercase letter.")
            )
        if not re.search(r"\d", password):
            errors.append(
                _("The password must contain at least one digit.")
            )
        if not re.search(r"[^A-Za-z0-9]", password):
            errors.append(
                _("The password must contain at least one special character.")
            )
        if errors:
            raise ValidationError(errors)

    def get_help_text(self):
        return _(
            "The password must contain at least one uppercase letter, "
            "one lowercase letter, one digit, and one special character."
        )


class PasswordHistoryValidator:
    """Refuse one of the person's last ``history`` passwords (RP-03).

    The current password counts as the most recent one. Each password set is
    recorded by :meth:`password_changed`, which Django calls once the account
    is saved with its new password; only the hashes of the last ``history``
    are kept. ``history=0`` turns the rule off. Without an account (a creation
    form) there is nothing to compare with.
    """

    def __init__(self, history=5):
        self.history = int(history)
        if self.history < 0:
            raise ValueError("The password history length cannot be negative.")

    def _recent_hashes(self, user):
        from django.contrib.auth import get_user_model

        from accounts.models import PasswordHistory

        # Read from the database, not from ``user`` : a caller that already set
        # the new password on the instance must not have it compared with itself.
        current = get_user_model()._base_manager.filter(pk=user.pk).values_list("password", flat=True).first()
        hashes = list(
            PasswordHistory.objects.filter(user_id=user.pk).values_list("password", flat=True)[: self.history]
        )
        if current and current not in hashes:
            hashes = [current, *hashes][: self.history]
        return hashes

    def validate(self, password, user=None):
        from django.contrib.auth.hashers import check_password, is_password_usable

        if not self.history or user is None or getattr(user, "pk", None) is None:
            return
        for encoded in self._recent_hashes(user):
            if is_password_usable(encoded) and check_password(password, encoded):
                raise ValidationError(
                    ngettext(
                        "This password is your current one. Choose a new password.",
                        "This password is one of your last %(count)d. Choose a password you have not used recently.",
                        self.history,
                    ) % {"count": self.history},
                    code="password_reused",
                    params={"count": self.history},
                )

    def password_changed(self, password, user=None):
        from django.contrib.auth.hashers import is_password_usable

        from accounts.models import PasswordHistory

        if not self.history or user is None or getattr(user, "pk", None) is None:
            return
        if not is_password_usable(user.password):
            return
        PasswordHistory.objects.create(user=user, password=user.password)
        kept = PasswordHistory.objects.filter(user=user).values_list("pk", flat=True)[: self.history]
        PasswordHistory.objects.filter(user=user).exclude(pk__in=list(kept)).delete()

    def get_help_text(self):
        return ngettext(
            "The password must differ from your current one.",
            "The password must differ from your last %(count)d passwords.",
            self.history,
        ) % {"count": self.history}
