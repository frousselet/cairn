# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Business impact analyses and their entries (ISO 22301 clause 8.2.2,
ISO/IEC 27001:2022 A.5.30).

An analysis holds one entry per assessed activity or essential asset
(RG-BCM-01), each with its impact grid (RG-BCM-02) and its recovery objectives
(RG-BCM-03). Entries are edited while the analysis is a draft (RG-BCM-04);
validation writes the figures of the essential assets and supersedes the
previous analysis of the same scopes (RG-BCM-05, RG-BCM-06).
See docs/specs/m10-continuity/business-impact-analysis.md and bia-entry.md.
"""

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext
from django.utils.translation import pgettext_lazy
from simple_history.models import HistoricalRecords

from context.models.base import ScopedModel
from continuity.constants import (
    BIA_DRAFT,
    BIA_IN_REVIEW,
    BIA_SUPERSEDED,
    BIA_VALIDATED,
    CRITICAL_MTD_HOURS,
    DEFAULT_FREQUENCY_MONTHS,
    DEFAULT_TIME_WINDOWS,
    MAX_FREQUENCY_MONTHS,
    MAX_TIME_WINDOWS,
    REFERENCE_PREFIXES,
    UNACCEPTABLE_SCORE,
    ImpactCategory,
    window_hours,
)
from core.completeness import Completeness, Requirement
from core.lifecycle import LifecycleProtectedError
from documents.models.policy import add_months


def default_time_windows():
    return list(DEFAULT_TIME_WINDOWS)


def time_window_errors(windows):
    """What is wrong with a list of window codes, or ``None``."""
    if not isinstance(windows, list) or not windows:
        return _("List at least one time window.")
    if len(windows) > MAX_TIME_WINDOWS:
        return _("List at most %(max)d time windows.") % {"max": MAX_TIME_WINDOWS}
    try:
        hours = [window_hours(code) for code in windows]
    except ValueError as exc:
        return _("%(code)s is not a time window : write a number followed by h, d, w or m (4h, 3d, 1w, 1m).") % {
            "code": exc.args[0],
        }
    if any(later <= earlier for earlier, later in zip(hours, hours[1:])):
        return _("The time windows must grow from the shortest to the longest.")
    return None


def format_hours(hours):
    """A duration in hours as written on an essential asset (RG-BCM-05) :
    ``24 h``, ``3 days``. Whole days from 48 hours on, hours below."""
    if hours is None:
        return ""
    value = Decimal(hours)
    if value >= 48 and value % 24 == 0:
        days = int(value // 24)
        return ngettext("%(n)d day", "%(n)d days", days) % {"n": days}
    text = str(int(value)) if value == value.to_integral_value() else format(value.normalize(), "f")
    return f"{text} h"


class BusinessImpactAnalysis(ScopedModel):
    """A business impact analysis over one perimeter."""

    REFERENCE_PREFIX = REFERENCE_PREFIXES["BusinessImpactAnalysis"]
    LIFECYCLE_NAME = "business_impact_analysis"

    name = models.CharField(_("Name"), max_length=255)
    description = models.TextField(_("Description"), blank=True, default="")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="owned_impact_analyses", verbose_name=_("Owner"),
    )
    time_windows = models.JSONField(_("Time windows"), default=default_time_windows)
    review_frequency_months = models.PositiveSmallIntegerField(
        _("Review frequency (months)"), default=DEFAULT_FREQUENCY_MONTHS,
        validators=[MinValueValidator(1), MaxValueValidator(MAX_FREQUENCY_MONTHS)],
    )
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="validated_impact_analyses", verbose_name=_("Validated by"), editable=False,
    )
    validated_at = models.DateTimeField(_("Validated at"), null=True, blank=True, editable=False)
    superseded_by = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="supersedes", verbose_name=_("Superseded by"), editable=False,
    )
    last_reminded_at = models.DateTimeField(_("Last reminded at"), null=True, blank=True, editable=False)
    history = HistoricalRecords()

    # What an analysis needs before it is submitted (RG-BCM-04).
    COMPLETENESS = Completeness(
        Requirement(
            "owner", _("assign an owner"),
            fields=["owner"], section="identity", blocking=False,
        ),
        Requirement(
            "entries", _("add an entry"),
            check=lambda analysis: analysis.entries.exists(),
            href=lambda analysis: f"{analysis.get_absolute_url()}#entries",
        ),
        Requirement(
            "complete_entries", _("set the recovery objectives of every entry"),
            check=lambda analysis: not analysis.incomplete_entries().exists(),
            when=lambda analysis: analysis.pk is not None and analysis.entries.exists(),
            href=lambda analysis: f"{analysis.get_absolute_url()}#entries",
        ),
        before=(BIA_IN_REVIEW, BIA_VALIDATED),
    )

    class Meta(ScopedModel.Meta):
        ordering = ["-created_at"]
        verbose_name = _("Business impact analysis")
        verbose_name_plural = _("Business impact analyses")

    def __str__(self):
        return f"{self.reference} : {self.name}"

    def get_absolute_url(self):
        return reverse("continuity:analysis-detail", args=[self.pk])

    @property
    def workflow_perm_namespace(self):
        return "continuity.bia"

    # --- Derived ----------------------------------------------------------

    @property
    def is_draft(self):
        return self.workflow_state == BIA_DRAFT

    @property
    def window_labels(self):
        return list(self.time_windows or [])

    def incomplete_entries(self):
        return self.entries.filter(
            models.Q(mtd_hours__isnull=True) | models.Q(rto_hours__isnull=True) | models.Q(rpo_hours__isnull=True)
        )

    @property
    def critical_entries(self):
        return self.entries.filter(mtd_hours__lte=CRITICAL_MTD_HOURS)

    @property
    def next_review_date(self):
        if not self.validated_at:
            return None
        return add_months(timezone.localdate(self.validated_at), self.review_frequency_months)

    @property
    def is_review_overdue(self):
        due = self.next_review_date
        return self.workflow_state == BIA_VALIDATED and due is not None and due < timezone.localdate()

    # --- Integrity --------------------------------------------------------

    def clean(self):
        super().clean()
        error = time_window_errors(self.time_windows)
        if error:
            raise ValidationError({"time_windows": error})
        if self.pk and not self._state.adding:
            stored = type(self).objects.filter(pk=self.pk).values("workflow_state", "time_windows").first()
            if stored and stored["time_windows"] != self.time_windows:
                if stored["workflow_state"] != BIA_DRAFT:
                    raise ValidationError({"time_windows": _("The time windows are changed while the analysis is a draft.")})
                if self.entries.exclude(impacts={}).exists():
                    raise ValidationError({
                        "time_windows": _("Clear the impacts of the entries before changing the time windows."),
                    })

    # --- Lifecycle side effects (RG-BCM-05, RG-BCM-06) --------------------

    def transition_to(self, target, user=None, comment=None, *, enforce_permission=False, save=True):
        with transaction.atomic():
            type(self).objects.select_for_update().filter(pk=self.pk).first()
            if target == BIA_VALIDATED:
                self.validated_by = user
                self.validated_at = timezone.now()
            result = super().transition_to(target, user, comment=comment, enforce_permission=enforce_permission, save=save)
            if target == BIA_VALIDATED and save:
                type(self).objects.filter(pk=self.pk).update(validated_by=user, validated_at=self.validated_at)
                self._write_asset_figures(user)
                self._supersede_previous(user)
        return result

    def _write_asset_figures(self, user):
        """RG-BCM-05 : the validated figures become those of the essential
        assets, as a recorded save naming the analysis."""
        reason = str(_("From %(ref)s")) % {"ref": self.reference}
        for entry in self.entries.exclude(essential_asset=None).select_related("essential_asset"):
            asset = entry.essential_asset
            asset.max_tolerable_downtime = format_hours(entry.mtd_hours)
            asset.recovery_time_objective = format_hours(entry.rto_hours)
            asset.recovery_point_objective = format_hours(entry.rpo_hours)
            asset._change_reason = reason
            asset._history_user = user
            asset.save(update_fields=[
                "max_tolerable_downtime", "recovery_time_objective", "recovery_point_objective", "updated_at",
            ])

    def _supersede_previous(self, user):
        """RG-BCM-06 : at most one validated analysis per set of scopes."""
        own = set(self.scopes.values_list("pk", flat=True))
        candidates = (
            type(self).objects.filter(workflow_state=BIA_VALIDATED)
            .exclude(pk=self.pk)
            .prefetch_related("scopes")
        )
        comment = str(_("Superseded by %(ref)s")) % {"ref": self.reference}
        for previous in candidates:
            if {scope.pk for scope in previous.scopes.all()} != own:
                continue
            previous.superseded_by = self
            type(previous).objects.filter(pk=previous.pk).update(superseded_by=self)
            previous.transition_to(BIA_SUPERSEDED, user, comment=comment, enforce_permission=False)


class BiaEntry(models.Model):
    """One assessed activity or essential asset of an analysis (RG-BCM-01)."""

    scope_parent_lookup = "analysis__scopes"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    analysis = models.ForeignKey(
        BusinessImpactAnalysis, on_delete=models.CASCADE, related_name="entries",
        verbose_name=_("Business impact analysis"),
    )
    activity = models.ForeignKey(
        "context.Activity", on_delete=models.PROTECT, null=True, blank=True,
        related_name="bia_entries", verbose_name=_("Activity"),
    )
    essential_asset = models.ForeignKey(
        "assets.EssentialAsset", on_delete=models.PROTECT, null=True, blank=True,
        related_name="bia_entries", verbose_name=_("Essential asset"),
    )
    impacts = models.JSONField(_("Impacts"), default=dict, blank=True)
    mtd_hours = models.DecimalField(
        _("Maximum tolerable downtime (MTD), in hours"), max_digits=8, decimal_places=2,
        null=True, blank=True, validators=[MinValueValidator(0)],
    )
    rto_hours = models.DecimalField(
        _("Recovery time objective (RTO), in hours"), max_digits=8, decimal_places=2,
        null=True, blank=True, validators=[MinValueValidator(0)],
    )
    rpo_hours = models.DecimalField(
        _("Recovery point objective (RPO), in hours"), max_digits=8, decimal_places=2,
        null=True, blank=True, validators=[MinValueValidator(0)],
    )
    minimum_service_level = models.TextField(_("Minimum service level"), blank=True, default="")
    peak_periods = models.TextField(_("Peak periods"), blank=True, default="")
    support_assets = models.ManyToManyField(
        "assets.SupportAsset", blank=True, related_name="bia_entries", verbose_name=_("Support assets"),
    )
    suppliers = models.ManyToManyField(
        "assets.Supplier", blank=True, related_name="bia_entries", verbose_name=_("Suppliers"),
    )
    sites = models.ManyToManyField(
        "context.Site", blank=True, related_name="bia_entries", verbose_name=_("Sites"),
    )
    notes = models.TextField(_("Notes"), blank=True, default="")
    order = models.PositiveIntegerField(_("Order"), default=0)
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated at"), auto_now=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ["analysis", "order", "created_at"]
        verbose_name = pgettext_lazy("impact analysis", "Entry")
        verbose_name_plural = pgettext_lazy("impact analysis", "Entries")
        constraints = [
            models.UniqueConstraint(
                fields=["analysis", "activity"], condition=models.Q(activity__isnull=False),
                name="continuity_bia_entry_unique_activity",
            ),
            models.UniqueConstraint(
                fields=["analysis", "essential_asset"], condition=models.Q(essential_asset__isnull=False),
                name="continuity_bia_entry_unique_asset",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(activity__isnull=False, essential_asset__isnull=True)
                    | models.Q(activity__isnull=True, essential_asset__isnull=False)
                ),
                name="continuity_bia_entry_one_target",
            ),
        ]

    def __str__(self):
        return f"{self.analysis.reference} : {self.target}"

    def get_absolute_url(self):
        return f"{self.analysis.get_absolute_url()}#entry-{self.pk}"

    @property
    def target(self):
        return self.activity or self.essential_asset

    @property
    def target_kind(self):
        return "activity" if self.activity_id else "essential_asset"

    # --- Derived (RG-BCM-03) ---------------------------------------------

    def scores(self):
        """``{category: [score or None per window]}`` aligned on the windows."""
        windows = self.analysis.window_labels
        result = {}
        for category in ImpactCategory.values:
            row = list((self.impacts or {}).get(category) or [])
            row = (row + [None] * len(windows))[: len(windows)]
            result[category] = row
        return result

    @property
    def worst_impact(self):
        values = [s for row in (self.impacts or {}).values() for s in (row or []) if s]
        return max(values) if values else None

    @property
    def suggested_mtd_hours(self):
        """The start of the first window where any category reaches 3 (shown,
        never imposed). The first window starts at 0."""
        windows = self.analysis.window_labels
        scores = self.scores()
        start = 0
        for index, code in enumerate(windows):
            if any((row[index] or 0) >= UNACCEPTABLE_SCORE for row in scores.values()):
                return Decimal(start)
            start = window_hours(code)
        return None

    @property
    def is_complete(self):
        return None not in (self.mtd_hours, self.rto_hours, self.rpo_hours)

    @property
    def is_critical(self):
        return self.mtd_hours is not None and self.mtd_hours <= CRITICAL_MTD_HOURS

    # --- Integrity (RG-BCM-01 to RG-BCM-04) ------------------------------

    def impacts_errors(self):
        impacts = self.impacts or {}
        if not isinstance(impacts, dict):
            return _("The impacts are a score per category and time window.")
        windows = self.analysis.window_labels if self.analysis_id else []
        for category, row in impacts.items():
            if category not in ImpactCategory.values:
                return _("%(category)s is not an impact category.") % {"category": category}
            if not isinstance(row, list) or len(row) > len(windows):
                return _("Give one score per time window.")
            filled = []
            for score in row:
                if score in (None, ""):
                    continue
                if not isinstance(score, int) or isinstance(score, bool) or not 1 <= score <= 4:
                    return _("An impact is scored from 1 (negligible) to 4 (critical).")
                filled.append(score)
            if any(later < earlier for earlier, later in zip(filled, filled[1:])):
                return _("An impact never decreases as the disruption lasts : %(category)s goes down.") % {
                    "category": ImpactCategory(category).label,
                }
        return None

    def clean(self):
        super().clean()
        errors = {}
        if bool(self.activity_id) == bool(self.essential_asset_id):
            errors["activity"] = _("Choose an activity or an essential asset, not both.")
        error = self.impacts_errors()
        if error:
            errors["impacts"] = error
        if self.mtd_hours is not None and self.rto_hours is not None and self.rto_hours > self.mtd_hours:
            errors["rto_hours"] = _("The recovery time objective (RTO) cannot exceed the maximum tolerable downtime (MTD).")
        if self.analysis_id:
            siblings = BiaEntry.objects.filter(analysis_id=self.analysis_id).exclude(pk=self.pk)
            if self.activity_id and siblings.filter(activity_id=self.activity_id).exists():
                errors["activity"] = _("This activity is already assessed in this analysis.")
            if self.essential_asset_id and siblings.filter(essential_asset_id=self.essential_asset_id).exists():
                errors["essential_asset"] = _("This essential asset is already assessed in this analysis.")
            if self.analysis.workflow_state != BIA_DRAFT:
                errors["analysis"] = _("The entries of an analysis are edited while it is a draft.")
        if errors:
            raise ValidationError(errors)

    def _assert_draft(self):
        state = BusinessImpactAnalysis.objects.filter(pk=self.analysis_id).values_list(
            "workflow_state", flat=True,
        ).first()
        if state is not None and state != BIA_DRAFT:
            raise LifecycleProtectedError(_("The entries of an analysis are edited while it is a draft."))

    def save(self, *args, **kwargs):
        self._assert_draft()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self._assert_draft()
        return super().delete(*args, **kwargs)
