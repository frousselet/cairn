# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Continuity plans and their recovery steps (ISO 22301 clause 8.4,
ISO/IEC 27001:2022 A.5.29, A.5.30).

A plan covers activities, assets and sites (RG-BCM-07); its ordered steps and
its coverage change while it is a draft (RG-BCM-08). Approval stamps who and
when and the first exercise date (RG-BCM-09); its recovery time is read
against the covered recovery time objectives (RG-BCM-10).
See docs/specs/m10-continuity/continuity-plan.md and recovery-step.md.
"""

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from context.models.base import ScopedModel
from continuity.constants import (
    ACTIVATION_ACTIVE,
    BIA_VALIDATED,
    DEFAULT_FREQUENCY_MONTHS,
    MAX_FREQUENCY_MONTHS,
    PLAN_ACTIVE,
    PLAN_DRAFT,
    PLAN_IN_REVIEW,
    PLAN_RETIRED,
    REFERENCE_PREFIXES,
    PlanType,
)
from core.completeness import Completeness, Requirement
from core.lifecycle import LifecycleProtectedError
from documents.models.policy import add_months

COVERAGE_FIELDS = ("activities", "essential_assets", "support_assets", "sites")


def steps_in_order(plan):
    """RG-BCM-07 : the target times never decrease along the steps."""
    targets = list(plan.steps.order_by("order", "created_at").values_list("target_minutes", flat=True))
    return all(later >= earlier for earlier, later in zip(targets, targets[1:]))


class ContinuityPlan(ScopedModel):
    """A business continuity, disaster recovery, crisis management or IT
    continuity plan."""

    REFERENCE_PREFIX = REFERENCE_PREFIXES["ContinuityPlan"]
    LIFECYCLE_NAME = "continuity_plan"

    name = models.CharField(_("Name"), max_length=255)
    plan_type = models.CharField(_("Type"), max_length=30, choices=PlanType.choices)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="owned_continuity_plans", verbose_name=_("Owner"),
    )
    strategy = models.TextField(_("Recovery strategy"), blank=True, default="")
    activation_criteria = models.TextField(_("Activation criteria"), blank=True, default="")
    activities = models.ManyToManyField(
        "context.Activity", blank=True, related_name="continuity_plans", verbose_name=_("Activities"),
    )
    essential_assets = models.ManyToManyField(
        "assets.EssentialAsset", blank=True, related_name="continuity_plans", verbose_name=_("Essential assets"),
    )
    support_assets = models.ManyToManyField(
        "assets.SupportAsset", blank=True, related_name="continuity_plans", verbose_name=_("Support assets"),
    )
    sites = models.ManyToManyField(
        "context.Site", blank=True, related_name="continuity_plans", verbose_name=_("Sites"),
    )
    requirements = models.ManyToManyField(
        "compliance.Requirement", blank=True, related_name="continuity_plans", verbose_name=_("Requirements"),
    )
    document = models.ForeignKey(
        "documents.Policy", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="continuity_plans", verbose_name=_("Plan document"),
    )
    exercise_frequency_months = models.PositiveSmallIntegerField(
        _("Exercise frequency (months)"), default=DEFAULT_FREQUENCY_MONTHS,
        validators=[MinValueValidator(1), MaxValueValidator(MAX_FREQUENCY_MONTHS)],
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="approved_continuity_plans", verbose_name=_("Approved by"), editable=False,
    )
    approved_at = models.DateTimeField(_("Approved at"), null=True, blank=True, editable=False)
    last_exercised_on = models.DateField(_("Last exercised on"), null=True, blank=True, editable=False)
    next_exercise_due = models.DateField(
        _("Next exercise due"), null=True, blank=True, db_index=True, editable=False,
    )
    last_reminded_at = models.DateTimeField(_("Last reminded at"), null=True, blank=True, editable=False)
    history = HistoricalRecords()

    # What a plan needs before it is submitted and approved (RG-BCM-09).
    COMPLETENESS = Completeness(
        Requirement(
            "owner", _("assign an owner"),
            fields=["owner"], section="identity", blocking=False,
        ),
        Requirement(
            "coverage", _("choose the activities, assets or sites covered"),
            any_of=list(COVERAGE_FIELDS), section="coverage",
        ),
        Requirement(
            "strategy", _("fill in the recovery strategy"),
            fields=["strategy"], section="strategy", blocking=False,
        ),
        Requirement(
            "activation_criteria", _("fill in the activation criteria"),
            fields=["activation_criteria"], section="strategy", blocking=False,
        ),
        Requirement(
            "steps", _("add a recovery step"),
            check=lambda plan: plan.steps.exists(),
            href=lambda plan: f"{plan.get_absolute_url()}#steps",
        ),
        Requirement(
            "steps_in_order", _("order the recovery steps by their target time"),
            check=steps_in_order,
            when=lambda plan: plan.pk is not None and plan.steps.exists(),
            href=lambda plan: f"{plan.get_absolute_url()}#steps",
        ),
        Requirement(
            "document", _("link the plan document"),
            fields=["document"], section="document", blocking=False,
        ),
        before=(PLAN_IN_REVIEW, PLAN_ACTIVE),
    )

    class Meta(ScopedModel.Meta):
        ordering = ["reference"]
        verbose_name = _("Continuity plan")
        verbose_name_plural = _("Continuity plans")

    def __str__(self):
        return f"{self.reference} : {self.name}"

    def get_absolute_url(self):
        return reverse("continuity:plan-detail", args=[self.pk])

    @property
    def workflow_perm_namespace(self):
        return "continuity.plan"

    # --- Derived (RG-BCM-10, RG-BCM-13) ----------------------------------

    @property
    def is_draft(self):
        return self.workflow_state == PLAN_DRAFT

    @property
    def is_active(self):
        return self.workflow_state == PLAN_ACTIVE

    @property
    def recovery_minutes(self):
        """The target time of the latest step."""
        return self.steps.aggregate(value=models.Max("target_minutes"))["value"]

    def covered_entries(self):
        """The entries of the validated analyses about what the plan covers,
        the latest validated first."""
        from continuity.models.bia import BiaEntry

        return (
            BiaEntry.objects.filter(analysis__workflow_state=BIA_VALIDATED)
            .filter(
                models.Q(activity__in=self.activities.all())
                | models.Q(essential_asset__in=self.essential_assets.all())
            )
            .select_related("analysis", "activity", "essential_asset")
            .order_by("-analysis__validated_at")
        )

    @property
    def smallest_covered_rto_hours(self):
        """The smallest recovery time objective of the covered targets, each
        read from its latest validated analysis."""
        seen, values = set(), []
        for entry in self.covered_entries():
            key = (entry.activity_id, entry.essential_asset_id)
            if key in seen:
                continue
            seen.add(key)
            if entry.rto_hours is not None:
                values.append(entry.rto_hours)
        return min(values) if values else None

    @property
    def rto_not_met(self):
        minutes, rto = self.recovery_minutes, self.smallest_covered_rto_hours
        if minutes is None or rto is None:
            return False
        return minutes > rto * 60

    @property
    def is_exercise_overdue(self):
        return (
            self.workflow_state == PLAN_ACTIVE
            and self.next_exercise_due is not None
            and self.next_exercise_due < timezone.localdate()
        )

    @property
    def active_activation(self):
        return self.activations.filter(workflow_state=ACTIVATION_ACTIVE).first()

    def feasibility(self):
        """RG-BCM-10, as one payload for the page, the API and the MCP tool."""
        rto = self.smallest_covered_rto_hours
        minutes = self.recovery_minutes
        return {
            "recovery_minutes": minutes,
            "smallest_covered_rto_hours": float(rto) if rto is not None else None,
            "rto_not_met": self.rto_not_met,
        }

    # --- Lifecycle side effects (RG-BCM-09, RG-BCM-11) -------------------

    def transition_to(self, target, user=None, comment=None, *, enforce_permission=False, save=True):
        from core.lifecycle import DomainRefusalError

        with transaction.atomic():
            type(self).objects.select_for_update().filter(pk=self.pk).first()
            if target == PLAN_RETIRED and self.activations.filter(workflow_state=ACTIVATION_ACTIVE).exists():
                raise DomainRefusalError(_("Stand down the active activation of the plan before retiring it."))
            if target == PLAN_ACTIVE:
                self.approved_by = user
                self.approved_at = timezone.now()
                if self.last_exercised_on is None:
                    self.next_exercise_due = add_months(timezone.localdate(), self.exercise_frequency_months)
            result = super().transition_to(target, user, comment=comment, enforce_permission=enforce_permission, save=save)
            if target == PLAN_ACTIVE and save:
                type(self).objects.filter(pk=self.pk).update(
                    approved_by=user, approved_at=self.approved_at, next_exercise_due=self.next_exercise_due,
                )
        return result

    def record_exercise(self, conducted_on):
        """RG-BCM-13 : a validated exercise moves the next exercise date."""
        if self.last_exercised_on is None or conducted_on >= self.last_exercised_on:
            self.last_exercised_on = conducted_on
        self.next_exercise_due = add_months(self.last_exercised_on, self.exercise_frequency_months)
        type(self).objects.filter(pk=self.pk).update(
            last_exercised_on=self.last_exercised_on, next_exercise_due=self.next_exercise_due,
        )

    def save(self, *args, **kwargs):
        if self.pk and not self._state.adding and self.last_exercised_on and self.workflow_state == PLAN_ACTIVE:
            # Keep the derived date in step with a frequency edit.
            self.next_exercise_due = add_months(self.last_exercised_on, self.exercise_frequency_months)
        super().save(*args, **kwargs)


class RecoveryStep(models.Model):
    """One ordered step of a plan (RG-BCM-07)."""

    scope_parent_lookup = "plan__scopes"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(
        ContinuityPlan, on_delete=models.CASCADE, related_name="steps", verbose_name=_("Continuity plan"),
    )
    order = models.PositiveIntegerField(_("Order"), default=0)
    title = models.CharField(_("Title"), max_length=255)
    description = models.TextField(_("Description"), blank=True, default="")
    owner_role = models.ForeignKey(
        "context.Role", on_delete=models.PROTECT, related_name="recovery_steps", verbose_name=_("Owner role"),
    )
    target_minutes = models.PositiveIntegerField(_("Target time (minutes after activation)"))
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated at"), auto_now=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ["plan", "order", "created_at"]
        verbose_name = _("Recovery step")
        verbose_name_plural = _("Recovery steps")

    def __str__(self):
        return f"{self.order}. {self.title}"

    def get_absolute_url(self):
        return f"{self.plan.get_absolute_url()}#steps"

    def clean(self):
        super().clean()
        if self.plan_id and self.plan.workflow_state != PLAN_DRAFT:
            raise ValidationError(_("The steps of a plan are changed while it is a draft : revise it first."))

    def _assert_draft(self):
        state = ContinuityPlan.objects.filter(pk=self.plan_id).values_list("workflow_state", flat=True).first()
        if state is not None and state != PLAN_DRAFT:
            raise LifecycleProtectedError(_("The steps of a plan are changed while it is a draft : revise it first."))

    def save(self, *args, **kwargs):
        self._assert_draft()
        if self._state.adding and not self.order:
            last = RecoveryStep.objects.filter(plan_id=self.plan_id).aggregate(value=models.Max("order"))["value"]
            self.order = (last or 0) + 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self._assert_draft()
        return super().delete(*args, **kwargs)


def move_step(step, direction):
    """Swap a step with its neighbour (``-1`` up, ``+1`` down); the plan must
    be a draft. Returns whether it moved."""
    siblings = list(RecoveryStep.objects.filter(plan_id=step.plan_id).order_by("order", "created_at"))
    index = next(i for i, s in enumerate(siblings) if s.pk == step.pk)
    other = index + direction
    if other < 0 or other >= len(siblings):
        return False
    siblings[index], siblings[other] = siblings[other], siblings[index]
    return reorder_steps(step.plan, [s.pk for s in siblings])


def reorder_steps(plan, step_ids):
    """Number the steps of ``plan`` in the order of ``step_ids`` (all of them)."""
    if plan.workflow_state != PLAN_DRAFT:
        raise LifecycleProtectedError(_("The steps of a plan are changed while it is a draft : revise it first."))
    steps = {s.pk: s for s in plan.steps.all()}
    ids = [uuid.UUID(str(i)) for i in step_ids]
    if set(ids) != set(steps) or len(ids) != len(steps):
        raise ValidationError(_("Give every step of the plan, once."))
    with transaction.atomic():
        for position, pk in enumerate(ids, start=1):
            step = steps[pk]
            if step.order != position:
                step.order = position
                step.save(update_fields=["order", "updated_at"])
    return True

