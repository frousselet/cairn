# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Constants of module 9 (training and awareness) : choices, lifecycle steps
and transitions.

The step and transition tables are the single source of truth of the three
lifecycles registered in ``training/lifecycles.py``. Each table declares its
``draft`` and ``archived`` steps explicitly. Step tuples are ``(code, label,
counts_in_reports, linkable, deletable, is_initial, is_terminal, tone)``;
transitions are ``(source, target, label, requires_comment,
permission_action)``. See docs/specs/m9-training/README.md §3.
"""

from django.db import models
from django.utils.translation import gettext_lazy as _, pgettext_lazy

REFERENCE_PREFIXES = {
    "TrainingCourse": "CRSE",
    "Competency": "CMPT",
    "TrainingCampaign": "TRCA",
}


class CourseType(models.TextChoices):
    AWARENESS = "awareness", _("Awareness")
    PHISHING_SIMULATION = "phishing_simulation", _("Phishing simulation")
    TECHNICAL = "technical", pgettext_lazy("training course type", "Technical")
    REGULATORY = "regulatory", pgettext_lazy("training course type", "Regulatory")
    ONBOARDING = "onboarding", _("Onboarding")
    MANAGEMENT = "management", pgettext_lazy("training course type", "Management")


class Delivery(models.TextChoices):
    ELEARNING = "elearning", _("E-learning")
    CLASSROOM = "classroom", _("Classroom")
    WEBINAR = "webinar", _("Webinar")
    SIMULATION = "simulation", pgettext_lazy("training delivery", "Simulation")
    READING = "reading", _("Reading")


class EnrolmentStatus(models.TextChoices):
    PENDING = "pending", _("To complete")
    COMPLETED = "completed", pgettext_lazy("training enrolment", "Completed")
    FAILED = "failed", pgettext_lazy("training enrolment", "Failed")
    EXCUSED = "excused", _("Excused")
    EXPIRED = "expired", _("Expired")


class EnrolmentChannel(models.TextChoices):
    TRAINER = "trainer", _("Recorded by the trainer")
    SELF = "self", _("Self-attested")
    IMPORT = "import", _("Imported")
    API = "api", _("API")
    MCP = "mcp", _("MCP server")


class CompetencyStatus(models.TextChoices):
    """RG-TRN-14 : derived, never stored."""

    UP_TO_DATE = "up_to_date", _("Up to date")
    EXPIRING = "expiring", _("Expiring")
    EXPIRED = "expired", pgettext_lazy("competency", "Expired")
    MISSING = "missing", _("Missing")


# ── TrainingCourse and Competency (same steps) ─────────────────

CATALOGUE_DRAFT = "draft"
CATALOGUE_ACTIVE = "active"
CATALOGUE_RETIRED = "archived"

CATALOGUE_STATES = [
    (CATALOGUE_DRAFT, _("Draft"), False, False, True, True, False, "neutral"),
    (CATALOGUE_ACTIVE, _("Active"), True, True, False, False, False, "success"),
    (CATALOGUE_RETIRED, _("Retired"), False, False, False, False, True, "muted"),
]

CATALOGUE_TRANSITIONS = [
    (CATALOGUE_DRAFT, CATALOGUE_ACTIVE, _("Activate"), False, "approve"),
    (CATALOGUE_ACTIVE, CATALOGUE_RETIRED, _("Retire"), True, "approve"),
    (CATALOGUE_DRAFT, CATALOGUE_RETIRED, _("Retire"), True, "update"),
]

COURSE_STATES = CATALOGUE_STATES
COURSE_TRANSITIONS = CATALOGUE_TRANSITIONS
COMPETENCY_STATES = CATALOGUE_STATES
COMPETENCY_TRANSITIONS = CATALOGUE_TRANSITIONS

# ── TrainingCampaign (as the acknowledgement campaign) ─────────

CAMPAIGN_DRAFT = "draft"
CAMPAIGN_RUNNING = "running"
CAMPAIGN_CLOSED = "closed"
CAMPAIGN_ARCHIVED = "archived"

CAMPAIGN_STATES = [
    (CAMPAIGN_DRAFT, _("Draft"), False, False, True, True, False, "neutral"),
    (CAMPAIGN_RUNNING, _("Running"), True, False, False, False, False, "info"),
    (CAMPAIGN_CLOSED, _("Closed"), True, False, False, False, False, "success"),
    (CAMPAIGN_ARCHIVED, _("Archived"), False, False, False, False, True, "muted"),
]

CAMPAIGN_TRANSITIONS = [
    (CAMPAIGN_DRAFT, CAMPAIGN_RUNNING, _("Launch"), False, "approve"),
    (CAMPAIGN_RUNNING, CAMPAIGN_CLOSED, _("Close"), False, "update"),
    (CAMPAIGN_CLOSED, CAMPAIGN_ARCHIVED, _("Archive"), True, "approve"),
    (CAMPAIGN_DRAFT, CAMPAIGN_ARCHIVED, _("Archive"), True, "approve"),
]

# Rules
PRIOR_COMPLETION_DAYS = 90  # RG-TRN-10
EXPIRING_WITHIN_DAYS = 60  # RG-TRN-14
TRAINING_REMINDER_DAYS = 7  # README §7
IMPORT_MAX_BYTES = 2 * 1024 * 1024  # §9.2
IMPORT_MAX_LINES = 10_000  # §9.2
