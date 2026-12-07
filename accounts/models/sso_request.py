# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""A single sign-on that left for the identity provider and has not come back.

The row is written when the browser is sent to the provider and deleted when
the answer arrives : an answer is accepted once, within ``SSO_REQUEST_SECONDS``,
by the browser that left (its key is also in a signed cookie of that browser).
The OpenID Connect nonce and PKCE verifier wait here, never in the browser.

No ``HistoricalRecords`` : a technical record of the transport, short-lived and
never edited. The sign-in itself is written to the access log.
"""

import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _


class SingleSignOnRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    protocol = models.CharField(_("Protocol"), max_length=8)
    #: The OpenID Connect ``state``, or the ``ID`` of the SAML request.
    key = models.CharField(_("Key"), max_length=128, unique=True)
    nonce = models.CharField(_("Nonce"), max_length=128, blank=True, default="")
    code_verifier = models.CharField(_("Code verifier"), max_length=128, blank=True, default="")
    next_url = models.CharField(_("Next address"), max_length=2000, blank=True, default="")
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _("Single sign-on in progress")
        verbose_name_plural = _("Single sign-ons in progress")

    def __str__(self):
        return f"{self.protocol} {self.created_at:%Y-%m-%d %H:%M}"
