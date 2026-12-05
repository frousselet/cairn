# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from core.completeness import Completeness, Requirement
from context.constants import (
    CollectionMethod,
    CriticalThresholdOperator,
    IndicatorFormat,
    IndicatorStatus,
    IndicatorType,
    PredefinedIndicatorSource,
    MeasurementFrequency,
)
from .base import ScopedModel


class Indicator(ScopedModel):
    REFERENCE_PREFIX = "INDC"

    name = models.CharField(_("Title"), max_length=255)
    description = models.TextField(_("Description"), blank=True, default="")
    indicator_type = models.CharField(
        _("Indicator type"),
        max_length=20,
        choices=IndicatorType.choices,
    )
    collection_method = models.CharField(
        _("Collection method"),
        max_length=20,
        choices=CollectionMethod.choices,
        default=CollectionMethod.MANUAL,
    )
    format = models.CharField(
        _("Format"),
        max_length=20,
        choices=IndicatorFormat.choices,
        default=IndicatorFormat.NUMBER,
    )
    unit = models.CharField(
        _("Unit"),
        max_length=50,
        blank=True,
        default="",
        help_text=_("Applicable only for number format."),
    )
    current_value = models.CharField(
        _("Current value"),
        max_length=255,
        blank=True,
        default="",
    )
    expected_level = models.CharField(
        _("Expected level"),
        max_length=255,
        blank=True,
        default="",
    )
    critical_threshold_operator = models.CharField(
        _("Critical threshold"),
        max_length=20,
        choices=CriticalThresholdOperator.choices,
        blank=True,
        default="",
    )
    critical_threshold_value = models.CharField(
        _("Critical threshold value"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("For numbers only. For booleans, the operator defines the threshold."),
    )
    critical_threshold_min = models.FloatField(
        _("Minimum threshold"),
        null=True,
        blank=True,
        help_text=_("Critical if the value falls below this minimum (numbers only)."),
    )
    critical_threshold_max = models.FloatField(
        _("Maximum threshold"),
        null=True,
        blank=True,
        help_text=_("Critical if the value exceeds this maximum (numbers only)."),
    )
    review_frequency = models.CharField(
        _("Review frequency"),
        max_length=20,
        choices=MeasurementFrequency.choices,
    )
    first_review_date = models.DateField(
        _("First review date"),
    )
    status = models.CharField(
        _("Status"),
        max_length=20,
        choices=IndicatorStatus.choices,
        default=IndicatorStatus.ACTIVE,
    )
    # Predefined Cairn indicator fields
    is_internal = models.BooleanField(
        _("Predefined Cairn indicator"),
        default=False,
    )
    internal_source = models.CharField(
        _("Predefined data source"),
        max_length=50,
        choices=PredefinedIndicatorSource.choices,
        blank=True,
        default="",
    )
    internal_source_parameter = models.CharField(
        _("Source parameter"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("Optional parameter, e.g. framework ID for compliance rate by framework."),
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_indicators",
        verbose_name=_("Owner"),
        null=True,
        blank=True,
        help_text=_("Person accountable for the indicator's measurement and review."),
    )
    linked_objectives = models.ManyToManyField(
        "context.Objective",
        blank=True,
        related_name="indicators",
        verbose_name=_("Linked objectives"),
        help_text=_("Objectives this indicator measures progress against (ISO 27001 §6.2 / §9.1)."),
    )
    linked_requirements = models.ManyToManyField(
        "compliance.Requirement",
        blank=True,
        related_name="indicators",
        verbose_name=_("Linked requirements"),
        help_text=_("Compliance requirements this indicator measures the satisfaction of."),
    )

    history = HistoricalRecords()

    # What makes the record useful : advice, nothing holds its lifecycle back.
    COMPLETENESS = Completeness(
        Requirement(
            "target", _("set the expected level"),
            fields=["expected_level"], section="thresholds", blocking=False,
        ),
        Requirement(
            "owner", _("assign an owner"),
            fields=["owner"], section="identity", blocking=False,
        ),
        Requirement(
            "objectives", _("link objectives"),
            fields=["linked_objectives"], section="relations", blocking=False,
        ),
        Requirement(
            "reading", _("record a measurement"),
            check=lambda indicator: indicator.measurements.exists(),
            # Readings are recorded on the page : the line leads to their card.
            href=lambda indicator: reverse("context:indicator-detail", args=[indicator.pk]) + "#measurements",
            blocking=False,
        ),
    )

    class Meta(ScopedModel.Meta):
        verbose_name = _("Indicator")
        verbose_name_plural = _("Indicators")

    def __str__(self):
        return f"{self.reference} : {self.name}"

    def get_absolute_url(self):
        return reverse("context:indicator-detail", args=[self.pk])

    def clean(self):
        super().clean()
        # Boolean format cannot have a unit
        if self.format == IndicatorFormat.BOOLEAN and self.unit:
            raise ValidationError(
                {"unit": _("A boolean indicator cannot have a unit.")}
            )
        # Boolean threshold operators must be is_true or is_false
        if self.format == IndicatorFormat.BOOLEAN and self.critical_threshold_operator:
            if self.critical_threshold_operator not in (
                CriticalThresholdOperator.IS_TRUE,
                CriticalThresholdOperator.IS_FALSE,
            ):
                raise ValidationError(
                    {
                        "critical_threshold_operator": _(
                            "A boolean indicator must use 'Is true' or 'Is false' as threshold."
                        )
                    }
                )
        # Number threshold operators must be below or above
        if self.format == IndicatorFormat.NUMBER and self.critical_threshold_operator:
            if self.critical_threshold_operator not in (
                CriticalThresholdOperator.BELOW,
                CriticalThresholdOperator.ABOVE,
            ):
                raise ValidationError(
                    {
                        "critical_threshold_operator": _(
                            "A number indicator must use 'Falls below' or 'Exceeds' as threshold."
                        )
                    }
                )
        # Min/max thresholds only for numbers
        if self.format != IndicatorFormat.NUMBER:
            if self.critical_threshold_min is not None or self.critical_threshold_max is not None:
                raise ValidationError(
                    _("Min/max thresholds are only applicable to number indicators.")
                )
        # Min must be less than max when both are set
        if (
            self.critical_threshold_min is not None
            and self.critical_threshold_max is not None
            and self.critical_threshold_min >= self.critical_threshold_max
        ):
            raise ValidationError(
                {
                    "critical_threshold_min": _(
                        "The minimum threshold must be less than the maximum threshold."
                    )
                }
            )
        # Predefined indicators must be organizational
        if self.is_internal and self.indicator_type != IndicatorType.ORGANIZATIONAL:
            raise ValidationError(
                {
                    "indicator_type": _(
                        "Predefined Cairn indicators must be of organizational type."
                    )
                }
            )
        # Predefined indicators must have a source
        if self.is_internal and not self.internal_source:
            raise ValidationError(
                {
                    "internal_source": _(
                        "A predefined indicator must have a data source."
                    )
                }
            )
        # First review date must be today or in the future (only on creation)
        if not self.pk and self.first_review_date:
            if self.first_review_date < timezone.localdate():
                raise ValidationError(
                    {
                        "first_review_date": _(
                            "The first review date must be today or in the future."
                        )
                    }
                )

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    @property
    def is_critical(self):
        """Check if the current value breaches any critical threshold."""
        if not self.current_value:
            return False
        if self.format == IndicatorFormat.BOOLEAN:
            if not self.critical_threshold_operator:
                return False
            current_bool = self.current_value.lower() in ("true", "1", "yes")
            if self.critical_threshold_operator == CriticalThresholdOperator.IS_FALSE:
                return not current_bool
            if self.critical_threshold_operator == CriticalThresholdOperator.IS_TRUE:
                return current_bool
        elif self.format == IndicatorFormat.NUMBER:
            try:
                current = float(self.current_value)
            except (ValueError, TypeError):
                return False
            # Check min/max thresholds first
            if self.critical_threshold_min is not None and current < self.critical_threshold_min:
                return True
            if self.critical_threshold_max is not None and current > self.critical_threshold_max:
                return True
            # Fallback to legacy operator + value
            if self.critical_threshold_operator and self.critical_threshold_value:
                try:
                    threshold = float(self.critical_threshold_value)
                except (ValueError, TypeError):
                    return False
                if self.critical_threshold_operator == CriticalThresholdOperator.BELOW:
                    return current < threshold
                if self.critical_threshold_operator == CriticalThresholdOperator.ABOVE:
                    return current > threshold
        return False

    def compute_internal_value(self):
        """Compute the value from Cairn internal data."""
        if not self.is_internal or not self.internal_source:
            return None

        source = self.internal_source

        if source == PredefinedIndicatorSource.GLOBAL_COMPLIANCE_RATE:
            return self._compute_global_compliance_rate()
        elif source == PredefinedIndicatorSource.FRAMEWORK_COMPLIANCE_RATE:
            return self._compute_framework_compliance_rate()
        elif source == PredefinedIndicatorSource.OBJECTIVE_PROGRESS:
            return self._compute_objective_progress()
        elif source == PredefinedIndicatorSource.RISK_TREATMENT_RATE:
            return self._compute_risk_treatment_rate()
        elif source == PredefinedIndicatorSource.APPROVED_SCOPES_RATE:
            return self._compute_approved_scopes_rate()
        elif source == PredefinedIndicatorSource.MANDATORY_ROLES_COVERAGE:
            return self._compute_mandatory_roles_coverage()
        elif source == PredefinedIndicatorSource.POLICIES_OVERDUE_REVIEW:
            return self._compute_policies_overdue_review()
        elif source == PredefinedIndicatorSource.ACKNOWLEDGEMENT_RATE:
            return self._compute_acknowledgement_rate()
        elif source == PredefinedIndicatorSource.CONTROL_EFFECTIVENESS_RATE:
            return self._compute_control_effectiveness_rate()
        elif source == PredefinedIndicatorSource.CONTROL_TESTS_OVERDUE:
            return self._compute_control_tests_overdue()
        elif source == PredefinedIndicatorSource.TRAINING_COMPLETION_RATE:
            return self._compute_training_completion_rate()
        elif source == PredefinedIndicatorSource.COMPETENCY_COVERAGE:
            return self._compute_competency_coverage()
        elif source == PredefinedIndicatorSource.PLANS_EXERCISED_ON_TIME:
            return self._compute_plans_exercised_on_time()
        elif source == PredefinedIndicatorSource.CRITICAL_ACTIVITIES_COVERED:
            return self._compute_critical_activities_covered()
        return None

    def _compute_global_compliance_rate(self):
        # Same computation as the dashboard's "Overall compliance" card:
        # average of the computed compliance (proportion of compliant
        # applicable requirements, from assessment results) over the
        # active reportable frameworks - NOT the stored compliance_level
        # field averaged over every framework.
        from compliance.services import overall_compliance_rate
        return str(overall_compliance_rate(precision=1))

    def _compute_framework_compliance_rate(self):
        if not self.internal_source_parameter:
            return None
        from compliance.models import Framework
        from compliance.services import annotate_compliance_segments
        try:
            fw = Framework.objects.get(pk=self.internal_source_parameter)
        except Framework.DoesNotExist:
            return None
        annotate_compliance_segments([fw])
        return str(round(fw.computed_compliance, 1))

    def _compute_objective_progress(self):
        from context.models import Objective
        from core.lifecycle import reportable
        objectives = reportable(Objective.objects.exclude(progress_percentage__isnull=True))
        if not objectives.exists():
            return "0"
        values = objectives.values_list("progress_percentage", flat=True)
        return str(round(sum(values) / len(values), 1))

    def _compute_risk_treatment_rate(self):
        from core.lifecycle import reportable
        from risks.models import Risk
        risks = reportable(Risk.objects.all())
        total = risks.count()
        if total == 0:
            return "0"
        treated = risks.exclude(treatment_decision="").exclude(
            treatment_decision__isnull=True
        ).count()
        return str(round(treated / total * 100, 1))

    def _compute_approved_scopes_rate(self):
        from context.models import Scope
        from core.lifecycle import reportable
        total = Scope.objects.exclude(workflow_state="archived").count()
        if total == 0:
            return "0"
        # "Approved" scopes are now those in their authoritative (in-force /
        # review) lifecycle step, read off the scope lifecycle's governance.
        approved = reportable(Scope.objects.exclude(workflow_state="archived")).count()
        return str(round(approved / total * 100, 1))

    def _compute_mandatory_roles_coverage(self):
        from django.db.models import Count
        from context.models import Role
        mandatory = Role.objects.filter(is_mandatory=True)
        total = mandatory.count()
        if total == 0:
            return "100"
        covered = mandatory.annotate(
            user_count=Count("assigned_users")
        ).filter(user_count__gt=0).count()
        return str(round(covered / total * 100, 1))

    def _compute_policies_overdue_review(self):
        # RG-DOC-12 : overdue is derived (an active document whose next review
        # date has passed), never a stored flag. "Active" is read off the
        # document lifecycle's reportable steps.
        from django.utils import timezone

        from core.lifecycle import reportable
        from documents.models import Policy

        overdue = reportable(Policy.objects.filter(
            next_review_date__isnull=False, next_review_date__lt=timezone.localdate(),
        ))
        return str(overdue.count())

    def _compute_acknowledgement_rate(self):
        # RG-DOC-19 over every campaign that counts in reports (running and
        # closed) : acknowledged rows / (all rows - excused rows).
        from core.lifecycle import reportable
        from documents.constants import AcknowledgementStatus
        from documents.models import AcknowledgementCampaign, PolicyAcknowledgement

        campaigns = reportable(AcknowledgementCampaign.objects.all())
        rows = PolicyAcknowledgement.objects.filter(campaign__in=campaigns.values("pk"))
        denominator = rows.exclude(status=AcknowledgementStatus.EXCUSED).count()
        if denominator == 0:
            return "0"
        acknowledged = rows.filter(status=AcknowledgementStatus.ACKNOWLEDGED).count()
        return str(round(acknowledged / denominator * 100, 1))

    def _compute_training_completion_rate(self):
        # RG-TRN-11 over every campaign that counts in reports (running and
        # closed) : completed enrolments / (all enrolments - excused ones).
        from core.lifecycle import reportable
        from training.constants import EnrolmentStatus
        from training.models import TrainingCampaign, TrainingEnrolment

        campaigns = reportable(TrainingCampaign.objects.all())
        rows = TrainingEnrolment.objects.filter(campaign__in=campaigns.values("pk"))
        denominator = rows.exclude(status=EnrolmentStatus.EXCUSED).count()
        if denominator == 0:
            return "0"
        completed = rows.filter(status=EnrolmentStatus.COMPLETED).count()
        return str(round(completed / denominator * 100, 1))

    def _compute_competency_coverage(self):
        # RG-TRN-15 over every active competency : the share of the (person,
        # required competency) pairs held up to date or expiring.
        from core.lifecycle import reportable
        from training.matrix import build_matrix
        from training.models import Competency

        competencies = reportable(Competency.objects.all()).prefetch_related(
            "required_for_roles", "required_for_groups", "satisfied_by",
        )
        cells = [cell for row in build_matrix(competencies) for cell in row.cells.values()]
        if not cells:
            return "0"
        covered = sum(1 for cell in cells if cell.covered)
        return str(round(covered / len(cells) * 100, 1))

    def _compute_control_effectiveness_rate(self):
        # RG-CTL-14 / RG-CTL-17 : effective controls over tested controls,
        # among the controls that count in reports (planned and implemented;
        # a proposed or retired control drops out). "Tested" means an
        # effectiveness other than not_tested, read off the stored derived
        # value.
        from controls.constants import ControlEffectiveness
        from controls.models import Control
        from core.lifecycle import reportable

        tested = reportable(Control.objects.all()).exclude(effectiveness=ControlEffectiveness.NOT_TESTED)
        denominator = tested.count()
        if denominator == 0:
            return "0"
        effective = tested.filter(effectiveness=ControlEffectiveness.EFFECTIVE).count()
        return str(round(effective / denominator * 100, 1))

    def _compute_control_tests_overdue(self):
        # RG-CTL-07 : overdue is derived (an active test whose next due date
        # has passed), never a lifecycle step.
        from django.utils import timezone

        from controls.models import ControlTest
        from core.lifecycle import reportable

        overdue = reportable(ControlTest.objects.filter(
            next_due_date__isnull=False, next_due_date__lt=timezone.localdate(),
        ))
        return str(overdue.count())

    def _compute_plans_exercised_on_time(self):
        # RG-BCM-13 : the share of the active plans whose next exercise date
        # has not passed. Overdue is derived, never a lifecycle step.
        from django.utils import timezone

        from continuity.models import ContinuityPlan
        from core.lifecycle import reportable

        plans = reportable(ContinuityPlan.objects.all())
        denominator = plans.count()
        if denominator == 0:
            return "0"
        late = plans.filter(next_exercise_due__isnull=False, next_exercise_due__lt=timezone.localdate()).count()
        return str(round((denominator - late) / denominator * 100, 1))

    def _compute_critical_activities_covered(self):
        # The critical entries (MTD within the critical threshold) of the
        # validated impact analyses whose activity or essential asset an
        # active plan covers, over all those critical entries.
        from django.db.models import Q

        from continuity.constants import CRITICAL_MTD_HOURS
        from continuity.models import BiaEntry, BusinessImpactAnalysis, ContinuityPlan
        from core.lifecycle import reportable, reportable_states

        entries = BiaEntry.objects.filter(
            analysis__workflow_state__in=reportable_states(BusinessImpactAnalysis),
            mtd_hours__lte=CRITICAL_MTD_HOURS,
        )
        denominator = entries.count()
        if denominator == 0:
            return "0"
        plans = reportable(ContinuityPlan.objects.all())
        covered = entries.filter(
            Q(activity__in=plans.values("activities")) | Q(essential_asset__in=plans.values("essential_assets")),
        ).count()
        return str(round(covered / denominator * 100, 1))

    def record_measurement(self, value, recorded_by=None, notes=""):
        """Record a new measurement for this indicator."""
        measurement = IndicatorMeasurement.objects.create(
            indicator=self,
            value=str(value),
            recorded_by=recorded_by,
            notes=notes,
        )
        self.current_value = str(value)
        self.save(update_fields=["current_value", "updated_at"])
        return measurement


class IndicatorMeasurement(models.Model):
    # Filed under the scopes of its parent : every surface resolves it
    # through core.scoping (lists, records, transitions, history, API, MCP).
    scope_parent_lookup = "indicator__scopes"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    indicator = models.ForeignKey(
        Indicator,
        on_delete=models.CASCADE,
        related_name="measurements",
        verbose_name=_("Indicator"),
    )
    value = models.CharField(_("Value"), max_length=255)
    # Use default=timezone.now (writable) instead of auto_now_add (immutable)
    # so callers can backdate measurements when importing historical series
    # (QA report CAIRN-IND-03). New rows still default to the current time.
    recorded_at = models.DateTimeField(
        _("Recorded at"), default=timezone.now, db_index=True
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="indicator_measurements",
        verbose_name=_("Recorded by"),
    )
    notes = models.TextField(_("Notes"), blank=True, default="")

    class Meta:
        ordering = ["-recorded_at"]
        verbose_name = _("Indicator measurement")
        verbose_name_plural = _("Indicator measurements")

    def __str__(self):
        return f"{self.indicator.reference} - {self.value} ({self.recorded_at:%Y-%m-%d})"
