# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""A webhook, and each delivery of an event to it.

A webhook belongs to the person who created it, and its deliveries carry
what that person may read : the permission and the scopes of the owner are
checked before an event leaves (``webhooks/delivery.py``). Nothing here is
filed under a scope : the subscription is a setting of its owner, like an
access token.
"""

import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from webhooks import crypto
from webhooks.constants import DeliveryState, WebhookAction

#: Why a delivery of a webhook turned off was never sent.
TURNED_OFF = "The webhook was turned off before this delivery was sent."


class Webhook(models.Model):
    """A subscription : an address that receives the events of the chosen modules."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(_("Name"), max_length=255)
    url = models.URLField(_("Address"), max_length=500)
    modules = models.JSONField(_("Modules"), default=list, blank=True)
    actions = models.JSONField(_("Events"), default=list)
    secret_encrypted = models.TextField(editable=False)
    secret_hint = models.CharField(max_length=4, editable=False, default="")
    is_active = models.BooleanField(_("Active"), default=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="webhooks",
        verbose_name=_("Owner"),
    )
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated at"), auto_now=True)

    # The history says who changed the address or the events, and when; the
    # secret never enters it.
    history = HistoricalRecords(excluded_fields=["secret_encrypted", "secret_hint"])

    class Meta:
        ordering = ["name"]
        verbose_name = _("Webhook")
        verbose_name_plural = _("Webhooks")

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("webhooks:webhook-detail", args=[self.pk])

    # ── The secret ──────────────────────────────────────────────────────────

    def set_secret(self, secret):
        """Store ``secret`` encrypted; the hint keeps its last four characters."""
        self.secret_encrypted = crypto.encrypt(secret)
        self.secret_hint = secret[-4:]

    def rotate_secret(self):
        """Give the webhook a new secret, saved, and return it in clear : it is shown once."""
        secret = crypto.generate_secret()
        self.set_secret(secret)
        self.save(update_fields=["secret_encrypted", "secret_hint", "updated_at"])
        return secret

    @property
    def secret(self):
        """The secret in clear, to sign a delivery. Raises ``crypto.UnreadableSecret``."""
        return crypto.decrypt(self.secret_encrypted)

    def save(self, *args, **kwargs):
        if not self.secret_encrypted:
            # A webhook always has a secret : the signature is not optional.
            self.set_secret(crypto.generate_secret())
        super().save(*args, **kwargs)
        if not self.is_active:
            # Turned off, it receives nothing : what it had still to send is cancelled.
            self.deliveries.filter(state__in=[DeliveryState.QUEUED, DeliveryState.PENDING]).update(
                state=DeliveryState.FAILED, next_attempt_at=None, leased_until=None,
                last_error=TURNED_OFF,
            )

    # ── What it receives ────────────────────────────────────────────────────

    def receives(self, module, action):
        """Whether an event of ``module`` (``context``) and ``action`` (``updated``) is sent here."""
        return action in self.actions and (not self.modules or module in self.modules)

    @property
    def module_labels(self):
        from webhooks.events import module_choices

        labels = dict(module_choices())
        return [labels.get(code, code) for code in self.modules]

    @property
    def action_labels(self):
        labels = dict(WebhookAction.choices)
        return [labels.get(code, code) for code in self.actions]


class WebhookDelivery(models.Model):
    """One event sent, or to be sent, to one webhook, and how its attempts went.

    A technical record : it is never edited by a person, and it is deleted
    once older than ``WEBHOOKS_RETENTION_DAYS``. What it carries is the
    payload as it was signed and sent.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    webhook = models.ForeignKey(
        Webhook, on_delete=models.CASCADE, related_name="deliveries", verbose_name=_("Webhook"),
    )
    event = models.CharField(_("Event"), max_length=150)
    # The record the event is about : ``context.Issue`` and its key. Empty for
    # a test event.
    model_label = models.CharField(max_length=100, blank=True, default="")
    entity_id = models.CharField(max_length=64, blank=True, default="")
    payload = models.JSONField(_("Payload"), default=dict)
    state = models.CharField(
        _("Status"), max_length=20, choices=DeliveryState.choices, default=DeliveryState.QUEUED,
    )
    # Set when the reach of the owner was checked as the event was captured
    # (a deletion : the record is gone by the time it is sent).
    reach_checked = models.BooleanField(default=False)
    attempts = models.PositiveSmallIntegerField(_("Attempts"), default=0)
    next_attempt_at = models.DateTimeField(_("Next attempt"), null=True, blank=True)
    leased_until = models.DateTimeField(null=True, blank=True)
    last_status_code = models.PositiveSmallIntegerField(_("Response code"), null=True, blank=True)
    last_error = models.CharField(_("Error"), max_length=500, blank=True, default="")
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True, db_index=True)
    delivered_at = models.DateTimeField(_("Delivered at"), null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Webhook delivery")
        verbose_name_plural = _("Webhook deliveries")
        indexes = [
            models.Index(fields=["state", "next_attempt_at"]),
            models.Index(fields=["webhook", "state", "model_label", "entity_id"]),
        ]

    def __str__(self):
        return f"{self.event} -> {self.webhook}"
