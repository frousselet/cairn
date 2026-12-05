# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""A real use of a continuity plan and its write-once log (RG-BCM-16 to
RG-BCM-19). See docs/specs/m10-continuity/plan-activation.md.

An activation is declared through :func:`continuity.services.activate_plan`,
which creates it and runs ``draft -> active`` in the same transaction : no
activation rests in its draft step.
"""

import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from context.models.base import BaseModel
from continuity.constants import ACTIVATION_ACTIVE, REFERENCE_PREFIXES, LogEntryKind
from core.lifecycle import LifecycleProtectedError


class PlanActivation(BaseModel):
    """An activation of a :class:`~continuity.models.plan.ContinuityPlan`."""

    REFERENCE_PREFIX = REFERENCE_PREFIXES["PlanActivation"]
    LIFECYCLE_NAME = "plan_activation"
    scope_parent_lookup = "plan__scopes"

    plan = models.ForeignKey(
        "continuity.ContinuityPlan", on_delete=models.PROTECT, related_name="activations",
        verbose_name=_("Continuity plan"),
    )
    incident = models.ForeignKey(
        "incidents.Incident", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="plan_activations", verbose_name=_("Incident"),
    )
    reason = models.TextField(_("Reason"))
    activated_at = models.DateTimeField(_("Activated at"), default=timezone.now, editable=False)
    activated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="continuity_activations", verbose_name=_("Activated by"), editable=False,
    )
    stood_down_at = models.DateTimeField(_("Stood down at"), null=True, blank=True, editable=False)
    stood_down_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="stood_down_continuity_activations", verbose_name=_("Stood down by"), editable=False,
    )
    achieved_recovery_minutes = models.PositiveIntegerField(
        _("Achieved recovery time (minutes)"), null=True, blank=True, editable=False,
    )
    history = HistoricalRecords()

    class Meta(BaseModel.Meta):
        ordering = ["-activated_at"]
        verbose_name = _("Plan activation")
        verbose_name_plural = _("Plan activations")
        constraints = [
            models.UniqueConstraint(
                fields=["plan"], condition=models.Q(workflow_state=ACTIVATION_ACTIVE),
                name="continuity_one_active_activation_per_plan",
            ),
        ]

    def __str__(self):
        return f"{self.reference} : {self.plan.name}"

    def get_absolute_url(self):
        return reverse("continuity:activation-detail", args=[self.pk])

    @property
    def workflow_perm_namespace(self):
        return "continuity.activation"

    @property
    def is_active(self):
        return self.workflow_state == ACTIVATION_ACTIVE

    @property
    def elapsed_minutes(self):
        """Minutes since activation, until the stand-down when there is one."""
        end = self.stood_down_at or timezone.now()
        return int((end - self.activated_at).total_seconds() // 60)

    @property
    def reached_step_ids(self):
        return set(
            self.log_entries.filter(kind=LogEntryKind.STEP_REACHED).exclude(step=None).values_list("step_id", flat=True)
        )

    # --- Lifecycle side effects (RG-BCM-17 to RG-BCM-19) -----------------

    def transition_to(self, target, user=None, comment=None, *, enforce_permission=False, save=True):
        """Activation and stand-down append their log line; standing down
        stamps who, when and the achieved recovery time (RG-BCM-18). Every
        surface reaches this, the generic transition endpoint included."""
        from django.db import transaction

        from continuity.constants import ACTIVATION_STOOD_DOWN

        with transaction.atomic():
            type(self).objects.select_for_update().filter(pk=self.pk).first()
            result = super().transition_to(target, user, comment=comment, enforce_permission=enforce_permission, save=save)
            if not save:
                return result
            if target == ACTIVATION_ACTIVE:
                ActivationLogEntry.objects.create(
                    activation=self, author=user, kind=LogEntryKind.ACTIVATED, text=self.reason,
                )
                from continuity.notifications import notify_plan_activated

                notify_plan_activated(self, actor=user)
            elif target == ACTIVATION_STOOD_DOWN:
                now = timezone.now()
                achieved = self.compute_achieved_minutes()
                type(self).objects.filter(pk=self.pk).update(
                    stood_down_at=now, stood_down_by=user, achieved_recovery_minutes=achieved,
                )
                self.stood_down_at, self.stood_down_by, self.achieved_recovery_minutes = now, user, achieved
                ActivationLogEntry.objects.create(
                    activation=self, author=user, kind=LogEntryKind.STOOD_DOWN,
                    text=comment or str(_("Stood down")),
                )
        return result

    def compute_achieved_minutes(self):
        """RG-BCM-18 : activation to the last step reached."""
        last = (
            self.log_entries.filter(kind=LogEntryKind.STEP_REACHED)
            .order_by("-logged_at").values_list("logged_at", flat=True).first()
        )
        if last is None:
            return None
        return max(0, int((last - self.activated_at).total_seconds() // 60))


class ActivationLogEntry(models.Model):
    """One line of an activation log, appended and never rewritten (RG-BCM-17).

    ``save()`` refuses a write against an existing row and ``delete()``
    refuses outright, as the incident chronology does. ``QuerySet.update()``,
    raw SQL and direct database access bypass Python : the history trail is
    what makes such a change visible.
    """

    scope_parent_lookup = "activation__plan__scopes"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    activation = models.ForeignKey(
        PlanActivation, on_delete=models.PROTECT, related_name="log_entries", verbose_name=_("Plan activation"),
    )
    logged_at = models.DateTimeField(_("Logged at"), auto_now_add=True, db_index=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="continuity_log_entries", verbose_name=_("Author"),
    )
    text = models.TextField(_("Text"))
    step = models.ForeignKey(
        "continuity.RecoveryStep", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="log_entries", verbose_name=_("Recovery step"),
    )
    kind = models.CharField(_("Kind"), max_length=20, choices=LogEntryKind.choices, default=LogEntryKind.NOTE)
    history = HistoricalRecords()

    class Meta:
        ordering = ["logged_at", "id"]
        verbose_name = _("Activation log entry")
        verbose_name_plural = _("Activation log entries")

    def __str__(self):
        return f"{self.activation.reference} {self.logged_at:%Y-%m-%d %H:%M} : {self.text[:60]}"

    def get_absolute_url(self):
        return f"{self.activation.get_absolute_url()}#log"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise LifecycleProtectedError(_("An activation log entry is never edited."))
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise LifecycleProtectedError(_("An activation log entry is never deleted."))
