# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The hashes of a person's last passwords (RP-03).

A row is written each time a password is set (``PasswordHistoryValidator.
password_changed``, which Django calls once the account is saved) and only the
most recent ``PASSWORD_HISTORY_COUNT`` are kept. The column holds the hash
exactly as ``User.password`` held it : the password itself is never stored.

No ``HistoricalRecords`` : a history of this table would keep copies of the
hashes that the pruning removes, which is what the rule asks not to keep.
"""

import uuid

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class PasswordHistory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="password_history",
        verbose_name=_("User"),
    )
    password = models.CharField(_("Password hash"), max_length=128)
    created_at = models.DateTimeField(_("Set at"), auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Previous password")
        verbose_name_plural = _("Previous passwords")

    def __str__(self):
        return f"{self.user_id} @ {self.created_at:%Y-%m-%d %H:%M}"
