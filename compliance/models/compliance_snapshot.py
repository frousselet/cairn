# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _


class FrameworkComplianceSnapshot(models.Model):
    """The compliance of one framework on one day, as it was computed then.

    The overall compliance is computed from the assessments as they stand, so
    its past cannot be read back from them : an assessment edited later would
    rewrite it. One row per framework and day keeps what the rate was, and the
    trend of the dashboard, of ``GET /api/v1/compliance/frameworks/overall-trend/``
    and of the ``get_overall_compliance_trend`` MCP tool is drawn from these
    rows only : a day with no row has no point, nothing is interpolated.

    Written by the daily ``compliance_snapshot`` command and, for the
    frameworks it scores, by the dashboard of the first reader of the day.
    A technical record, computed and never edited : it has no lifecycle and no
    history of its own.
    """

    # Filed under the scopes of its framework.
    scope_parent_lookup = "framework__scopes"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    framework = models.ForeignKey(
        "compliance.Framework",
        on_delete=models.CASCADE,
        related_name="compliance_snapshots",
        verbose_name=_("Framework"),
    )
    day = models.DateField(_("Day"), db_index=True)
    compliance = models.PositiveSmallIntegerField(_("Compliance (%)"))
    requirement_count = models.PositiveIntegerField(_("Applicable requirements"), default=0)
    recorded_at = models.DateTimeField(_("Recorded at"), auto_now=True)

    class Meta:
        ordering = ["day"]
        verbose_name = _("Compliance snapshot")
        verbose_name_plural = _("Compliance snapshots")
        constraints = [
            models.UniqueConstraint(fields=["framework", "day"], name="unique_framework_compliance_day"),
        ]

    def __str__(self):
        return f"{self.framework_id} {self.day:%Y-%m-%d} {self.compliance}%"
