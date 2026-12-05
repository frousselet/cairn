# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""A test of a continuity plan (ISO 22301 clause 8.5, ISO/IEC 27001:2022 A.5.30).

Results are recorded while it is planned, then frozen (RG-BCM-12); validation
moves the plan's next exercise date (RG-BCM-13); a partial or failed exercise
raises one finding (RG-BCM-15).
See docs/specs/m10-continuity/continuity-exercise.md.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from context.models.base import BaseModel
from continuity.constants import (
    EXERCISE_CONDUCTED,
    EXERCISE_PLANNED,
    EXERCISE_VALIDATED,
    PLAN_ACTIVE,
    REFERENCE_PREFIXES,
    ExerciseOutcome,
    ExerciseType,
)
from core.completeness import Completeness, Requirement

FROZEN_FIELDS = (
    "plan_id", "conducted_on", "achieved_recovery_minutes", "outcome", "lessons_learned",
)
NEEDS_LESSONS = (ExerciseOutcome.PARTIAL, ExerciseOutcome.FAIL)


class ContinuityExercise(BaseModel):
    """An exercise of a :class:`~continuity.models.plan.ContinuityPlan`."""

    REFERENCE_PREFIX = REFERENCE_PREFIXES["ContinuityExercise"]
    LIFECYCLE_NAME = "continuity_exercise"
    scope_parent_lookup = "plan__scopes"

    plan = models.ForeignKey(
        "continuity.ContinuityPlan", on_delete=models.PROTECT, related_name="exercises",
        verbose_name=_("Continuity plan"),
    )
    name = models.CharField(_("Name"), max_length=255)
    exercise_type = models.CharField(_("Type"), max_length=30, choices=ExerciseType.choices)
    scheduled_on = models.DateField(_("Scheduled on"))
    facilitator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="facilitated_continuity_exercises", verbose_name=_("Facilitator"),
    )
    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="continuity_exercises", verbose_name=_("Participants"),
    )
    scenario = models.TextField(_("Scenario"), blank=True, default="")
    objectives = models.TextField(_("Objectives"), blank=True, default="")
    conducted_on = models.DateField(_("Conducted on"), null=True, blank=True)
    achieved_recovery_minutes = models.PositiveIntegerField(
        _("Achieved recovery time (minutes)"), null=True, blank=True,
    )
    outcome = models.CharField(_("Outcome"), max_length=10, choices=ExerciseOutcome.choices, blank=True, default="")
    lessons_learned = models.TextField(_("Lessons learned"), blank=True, default="")
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="validated_continuity_exercises", verbose_name=_("Validated by"), editable=False,
    )
    validated_at = models.DateTimeField(_("Validated at"), null=True, blank=True, editable=False)
    history = HistoricalRecords()

    # What an exercise needs before its results are recorded (RG-BCM-12).
    COMPLETENESS = Completeness(
        Requirement(
            "scenario", _("describe the scenario"),
            fields=["scenario"], section="scenario", blocking=False,
        ),
        Requirement(
            "conducted_on", _("set the conduct date"),
            fields=["conducted_on"], section="results",
        ),
        Requirement(
            "outcome", _("record the outcome"),
            fields=["outcome"], section="results",
        ),
        Requirement(
            "lessons_learned", _("fill in the lessons learned"),
            fields=["lessons_learned"], section="results",
            when=lambda exercise: exercise.outcome in NEEDS_LESSONS,
        ),
        Requirement(
            "achieved_recovery_minutes", _("record the achieved recovery time"),
            fields=["achieved_recovery_minutes"], section="results", blocking=False,
        ),
        before=(EXERCISE_CONDUCTED, EXERCISE_VALIDATED),
    )

    class Meta(BaseModel.Meta):
        ordering = ["-scheduled_on", "-created_at"]
        verbose_name = _("Continuity exercise")
        verbose_name_plural = _("Continuity exercises")

    def __str__(self):
        return f"{self.reference} : {self.name}"

    def get_absolute_url(self):
        return reverse("continuity:exercise-detail", args=[self.pk])

    @property
    def workflow_perm_namespace(self):
        return "continuity.exercise"

    @property
    def is_frozen(self):
        return self.workflow_state not in (EXERCISE_PLANNED, "", None)

    # --- Derived (RG-BCM-14, RG-BCM-15) ----------------------------------

    @property
    def objective_met(self):
        """Achieved recovery minutes within the plan's smallest covered RTO,
        when both are known; ``None`` otherwise."""
        rto = self.plan.smallest_covered_rto_hours
        if self.achieved_recovery_minutes is None or rto is None:
            return None
        return self.achieved_recovery_minutes <= rto * 60

    @property
    def needs_finding(self):
        return (
            self.workflow_state == EXERCISE_VALIDATED
            and self.outcome in NEEDS_LESSONS
            and not self.findings.exists()
        )

    # --- Integrity --------------------------------------------------------

    def clean(self):
        super().clean()
        errors = {}
        if self.conducted_on and self.conducted_on > timezone.localdate():
            errors["conducted_on"] = _("The exercise date cannot be in the future.")
        if self._state.adding and self.plan_id and self.plan.workflow_state != PLAN_ACTIVE:
            errors["plan"] = _("An exercise tests an active plan.")
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self._state.adding and self.plan_id:
            from continuity.models.plan import ContinuityPlan

            state = ContinuityPlan.objects.filter(pk=self.plan_id).values_list("workflow_state", flat=True).first()
            if state != PLAN_ACTIVE:
                raise ValidationError(_("An exercise tests an active plan."))
        elif self.pk:
            stored = type(self).objects.filter(pk=self.pk).values("workflow_state", *FROZEN_FIELDS).first()
            if stored and stored["workflow_state"] != EXERCISE_PLANNED:
                changed = [f for f in FROZEN_FIELDS if stored[f] != getattr(self, f)]
                if changed:
                    raise ValidationError(_("The results of a conducted exercise are frozen."))
        super().save(*args, **kwargs)

    # --- Lifecycle side effects (RG-BCM-12, RG-BCM-13) -------------------

    def transition_to(self, target, user=None, comment=None, *, enforce_permission=False, save=True):
        from continuity.models.plan import ContinuityPlan
        from core.lifecycle import DomainRefusalError

        with transaction.atomic():
            plan = ContinuityPlan.objects.select_for_update().get(pk=self.plan_id)
            if target == EXERCISE_CONDUCTED and self.conducted_on and self.conducted_on > timezone.localdate():
                raise DomainRefusalError(_("The exercise date cannot be in the future."))
            if target == EXERCISE_VALIDATED:
                self.validated_by = user
                self.validated_at = timezone.now()
            result = super().transition_to(target, user, comment=comment, enforce_permission=enforce_permission, save=save)
            if target == EXERCISE_VALIDATED and save:
                type(self).objects.filter(pk=self.pk).update(validated_by=user, validated_at=self.validated_at)
                plan.record_exercise(self.conducted_on)
            if target == EXERCISE_CONDUCTED and save and user is not None:
                from accounts.notifications import notify_lifecycle_submitted

                notify_lifecycle_submitted(self, actor=user)
        return result

    # --- Finding (RG-BCM-15) ---------------------------------------------

    def raise_finding(self, user, finding_type, recommendation=""):
        from compliance.constants import FindingSource
        from compliance.models import Finding
        from core.lifecycle import DomainRefusalError

        if self.workflow_state != EXERCISE_VALIDATED or self.outcome not in NEEDS_LESSONS:
            raise DomainRefusalError(_("A finding is raised from a validated partial or failed exercise."))
        with transaction.atomic():
            type(self).objects.select_for_update().filter(pk=self.pk).first()
            if self.findings.exists():
                raise DomainRefusalError(_("A finding was already raised from this exercise."))
            finding = Finding(
                source=FindingSource.CONTINUITY_EXERCISE,
                continuity_exercise=self,
                finding_type=finding_type,
                description=self.lessons_learned,
                recommendation=recommendation or "",
                evidence=str(_("Exercise %(ref)s of %(plan)s, conducted on %(date)s.")) % {
                    "ref": self.reference, "plan": self.plan.reference, "date": self.conducted_on.isoformat(),
                },
                assessor=user,
                created_by=user,
            )
            finding.full_clean(exclude=["reference"])
            finding.save()
            finding.requirements.set(self.plan.requirements.all())
        return finding
