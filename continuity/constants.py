# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Constants of module 10 (business continuity) : choices, lifecycle steps and
transitions.

The step and transition tables are the single source of truth of the four
lifecycles registered in ``continuity/lifecycles.py``. Each table declares its
``draft`` and ``archived`` steps explicitly : when they are absent,
``lifecycle_from_state_flags`` appends generic bookends whose edges carry no
``permission_action``. Step tuples are ``(code, label, counts_in_reports,
linkable, deletable, is_initial, is_terminal, tone)``; transitions are
``(source, target, label, requires_comment, permission_action)``.
"""

import re

from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

REFERENCE_PREFIXES = {
    "BusinessImpactAnalysis": "BIAN",
    "ContinuityPlan": "BCPL",
    "ContinuityExercise": "BCEX",
    "PlanActivation": "BCAC",
}


class ImpactCategory(models.TextChoices):
    """The impact categories of a business impact analysis (RG-BCM-02)."""

    FINANCIAL = "financial", pgettext_lazy("impact category", "Financial")
    OPERATIONAL = "operational", pgettext_lazy("impact category", "Operational")
    LEGAL = "legal", pgettext_lazy("impact category", "Legal and regulatory")
    REPUTATIONAL = "reputational", pgettext_lazy("impact category", "Reputational")
    SAFETY = "safety", pgettext_lazy("impact category", "Health and safety")


class ImpactScore(models.IntegerChoices):
    NEGLIGIBLE = 1, pgettext_lazy("impact score", "1 : negligible")
    MODERATE = 2, pgettext_lazy("impact score", "2 : moderate")
    SERIOUS = 3, pgettext_lazy("impact score", "3 : serious")
    CRITICAL = 4, pgettext_lazy("impact score", "4 : critical")


# RG-BCM-03 : the first score that makes a disruption unacceptable.
UNACCEPTABLE_SCORE = 3
# An entry is critical when it must come back within a day.
CRITICAL_MTD_HOURS = 24

DEFAULT_TIME_WINDOWS = ["4h", "24h", "72h", "1w", "1m"]
TIME_WINDOW_RE = re.compile(r"^([1-9][0-9]{0,3})([hdwm])$")
TIME_WINDOW_UNIT_HOURS = {"h": 1, "d": 24, "w": 24 * 7, "m": 24 * 30}
MAX_TIME_WINDOWS = 10


def window_hours(code):
    """The length in hours of a window code (``4h``, ``3d``, ``1w``, ``1m`` : a
    month counts 30 days). Raises ``ValueError`` on a malformed code."""
    match = TIME_WINDOW_RE.match(str(code or ""))
    if not match:
        raise ValueError(code)
    return int(match.group(1)) * TIME_WINDOW_UNIT_HOURS[match.group(2)]


class PlanType(models.TextChoices):
    BUSINESS_CONTINUITY = "business_continuity", pgettext_lazy("plan type", "Business continuity plan")
    DISASTER_RECOVERY = "disaster_recovery", pgettext_lazy("plan type", "Disaster recovery plan")
    CRISIS_MANAGEMENT = "crisis_management", pgettext_lazy("plan type", "Crisis management plan")
    ICT_CONTINUITY = "ict_continuity", pgettext_lazy("plan type", "Information systems continuity plan")


class ExerciseType(models.TextChoices):
    TABLETOP = "tabletop", pgettext_lazy("exercise type", "Tabletop")
    WALKTHROUGH = "walkthrough", pgettext_lazy("exercise type", "Walkthrough")
    SIMULATION = "simulation", pgettext_lazy("exercise type", "Simulation")
    TECHNICAL_RECOVERY = "technical_recovery", pgettext_lazy("exercise type", "Technical recovery")
    FULL_INTERRUPTION = "full_interruption", pgettext_lazy("exercise type", "Full interruption")


class ExerciseOutcome(models.TextChoices):
    SUCCESS = "success", pgettext_lazy("exercise outcome", "Success")
    PARTIAL = "partial", pgettext_lazy("exercise outcome", "Partial")
    FAIL = "fail", pgettext_lazy("exercise outcome", "Fail")


class LogEntryKind(models.TextChoices):
    ACTIVATED = "activated", pgettext_lazy("activation log", "Plan activated")
    NOTE = "note", pgettext_lazy("activation log", "Note")
    STEP_REACHED = "step_reached", pgettext_lazy("activation log", "Step reached")
    STOOD_DOWN = "stood_down", pgettext_lazy("activation log", "Stood down")


# ── BusinessImpactAnalysis ──────────────────────────────────

BIA_DRAFT = "draft"
BIA_IN_REVIEW = "in_review"
BIA_VALIDATED = "validated"
BIA_SUPERSEDED = "archived"

BIA_STATES = [
    (BIA_DRAFT, _("Draft"), False, False, True, True, False, "neutral"),
    (BIA_IN_REVIEW, _("In review"), False, False, False, False, False, "info"),
    (BIA_VALIDATED, pgettext_lazy("impact analysis", "Validated"), True, True, False, False, False, "success"),
    (BIA_SUPERSEDED, pgettext_lazy("impact analysis", "Superseded"), False, False, False, False, True, "muted"),
]

BIA_TRANSITIONS = [
    (BIA_DRAFT, BIA_IN_REVIEW, _("Submit for review"), False, "update"),
    (BIA_IN_REVIEW, BIA_DRAFT, pgettext_lazy("impact analysis", "Send back"), True, "approve"),
    (BIA_IN_REVIEW, BIA_VALIDATED, pgettext_lazy("impact analysis", "Validate"), False, "approve"),
    (BIA_VALIDATED, BIA_SUPERSEDED, pgettext_lazy("impact analysis", "Archive"), True, "approve"),
]

# ── ContinuityPlan ──────────────────────────────────────────

PLAN_DRAFT = "draft"
PLAN_IN_REVIEW = "in_review"
PLAN_ACTIVE = "active"
PLAN_RETIRED = "archived"

PLAN_STATES = [
    (PLAN_DRAFT, _("Draft"), False, False, True, True, False, "neutral"),
    (PLAN_IN_REVIEW, _("In review"), False, False, False, False, False, "info"),
    (PLAN_ACTIVE, pgettext_lazy("continuity plan", "Active"), True, True, False, False, False, "success"),
    (PLAN_RETIRED, pgettext_lazy("continuity plan", "Retired"), False, False, False, False, True, "muted"),
]

PLAN_TRANSITIONS = [
    (PLAN_DRAFT, PLAN_IN_REVIEW, _("Submit for review"), False, "update"),
    (PLAN_IN_REVIEW, PLAN_DRAFT, pgettext_lazy("continuity plan", "Send back"), True, "approve"),
    (PLAN_IN_REVIEW, PLAN_ACTIVE, pgettext_lazy("continuity plan", "Approve"), False, "approve"),
    (PLAN_ACTIVE, PLAN_DRAFT, pgettext_lazy("continuity plan", "Revise"), True, "update"),
    (PLAN_ACTIVE, PLAN_RETIRED, pgettext_lazy("continuity plan", "Retire"), True, "approve"),
    (PLAN_DRAFT, PLAN_RETIRED, pgettext_lazy("continuity plan", "Retire"), True, "update"),
]

# ── ContinuityExercise ──────────────────────────────────────

EXERCISE_PLANNED = "draft"
EXERCISE_CONDUCTED = "conducted"
EXERCISE_VALIDATED = "validated"
EXERCISE_ARCHIVED = "archived"

EXERCISE_STATES = [
    (EXERCISE_PLANNED, pgettext_lazy("continuity exercise", "Planned"), False, False, True, True, False, "neutral"),
    (EXERCISE_CONDUCTED, pgettext_lazy("continuity exercise", "Conducted"), False, False, False, False, False, "info"),
    (EXERCISE_VALIDATED, pgettext_lazy("continuity exercise", "Validated"), True, False, False, False, False, "success"),
    (EXERCISE_ARCHIVED, pgettext_lazy("continuity exercise", "Archived"), False, False, False, False, True, "muted"),
]

EXERCISE_TRANSITIONS = [
    (EXERCISE_PLANNED, EXERCISE_CONDUCTED, pgettext_lazy("continuity exercise", "Record results"), False, "update"),
    (EXERCISE_CONDUCTED, EXERCISE_PLANNED, pgettext_lazy("continuity exercise", "Send back"), True, "approve"),
    (EXERCISE_CONDUCTED, EXERCISE_VALIDATED, pgettext_lazy("continuity exercise", "Validate"), False, "approve"),
    (EXERCISE_PLANNED, EXERCISE_ARCHIVED, pgettext_lazy("continuity exercise", "Cancel"), True, "update"),
    (EXERCISE_VALIDATED, EXERCISE_ARCHIVED, pgettext_lazy("continuity exercise", "Archive"), True, "approve"),
]

# ── PlanActivation ──────────────────────────────────────────
#
# The engine needs exactly one draft step. An activation exists from the
# moment it is declared : the activation service creates it and runs
# ``draft -> active`` in the same transaction (README §3.4), so the move is a
# recorded transition and no activation rests in ``draft``.

ACTIVATION_DECLARED = "draft"
ACTIVATION_ACTIVE = "active"
ACTIVATION_STOOD_DOWN = "stood_down"
ACTIVATION_ARCHIVED = "archived"

ACTIVATION_STATES = [
    (ACTIVATION_DECLARED, pgettext_lazy("plan activation", "Declared"), False, False, False, True, False, "neutral"),
    (ACTIVATION_ACTIVE, pgettext_lazy("plan activation", "Active"), True, False, False, False, False, "danger"),
    (ACTIVATION_STOOD_DOWN, pgettext_lazy("plan activation", "Stood down"), True, False, False, False, False, "success"),
    (ACTIVATION_ARCHIVED, pgettext_lazy("plan activation", "Archived"), False, False, False, False, True, "muted"),
]

ACTIVATION_TRANSITIONS = [
    (ACTIVATION_DECLARED, ACTIVATION_ACTIVE, pgettext_lazy("plan activation", "Activate"), False, "create"),
    (ACTIVATION_ACTIVE, ACTIVATION_STOOD_DOWN, pgettext_lazy("plan activation", "Stand down"), True, "update"),
    (ACTIVATION_STOOD_DOWN, ACTIVATION_ARCHIVED, pgettext_lazy("plan activation", "Archive"), True, "approve"),
]

# Reviews, exercises and reminders
DEFAULT_FREQUENCY_MONTHS = 12
MAX_FREQUENCY_MONTHS = 36
EXERCISE_DUE_REMINDER_DAYS = 30
OVERDUE_REMINDER_INTERVAL_DAYS = 7
