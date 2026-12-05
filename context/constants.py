# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy


class IssueType(models.TextChoices):
    INTERNAL = "internal", _("Internal")
    EXTERNAL = "external", _("External")


INTERNAL_CATEGORIES = [
    "strategic",
    "organizational",
    "human_resources",
    "technical",
    "financial",
    "cultural",
]

EXTERNAL_CATEGORIES = [
    "political",
    "economic",
    "social",
    "technological",
    "legal",
    "environmental",
    "competitive",
    "regulatory",
]


class IssueCategory(models.TextChoices):
    # Internal
    STRATEGIC = "strategic", _("Strategic")
    ORGANIZATIONAL = "organizational", _("Organizational")
    HUMAN_RESOURCES = "human_resources", _("Human resources")
    TECHNICAL = "technical", _("Technical")
    FINANCIAL = "financial", _("Financial")
    CULTURAL = "cultural", _("Cultural")
    # External
    POLITICAL = "political", _("Political")
    ECONOMIC = "economic", _("Economic")
    SOCIAL = "social", _("Social")
    TECHNOLOGICAL = "technological", _("Technological")
    LEGAL = "legal", _("Legal")
    ENVIRONMENTAL = "environmental", _("Environmental")
    COMPETITIVE = "competitive", _("Competitive")
    REGULATORY = "regulatory", _("Regulatory")


class ImpactLevel(models.TextChoices):
    LOW = "low", _("Low")
    MEDIUM = "medium", _("Medium")
    HIGH = "high", _("High")
    CRITICAL = "critical", _("Critical")


class Trend(models.TextChoices):
    IMPROVING = "improving", _("Improving")
    STABLE = "stable", _("Stable")
    DEGRADING = "degrading", _("Degrading")


class IssueStatus(models.TextChoices):
    IDENTIFIED = "identified", _("Identified")
    ACTIVE = "active", _("Active")
    MONITORED = "monitored", _("Monitored")
    CLOSED = "closed", _("Closed")


class StakeholderCategory(models.TextChoices):
    EXECUTIVE_MANAGEMENT = "executive_management", _("Executive management")
    EMPLOYEES = "employees", _("Employees")
    CUSTOMERS = "customers", _("Customers")
    SUPPLIERS = "suppliers", _("Suppliers")
    PARTNERS = "partners", _("Partners")
    REGULATORS = "regulators", _("Regulators")
    SHAREHOLDERS = "shareholders", _("Shareholders")
    INSURERS = "insurers", _("Insurers")
    PUBLIC = "public", _("General public")
    COMPETITORS = "competitors", _("Competitors")
    UNIONS = "unions", _("Unions")
    AUDITORS = "auditors", _("Auditors")
    OTHER = "other", _("Other")


class InfluenceLevel(models.TextChoices):
    LOW = "low", _("Low")
    MEDIUM = "medium", _("Medium")
    HIGH = "high", _("High")


class ExpectationType(models.TextChoices):
    REQUIREMENT = "requirement", _("Requirement")
    EXPECTATION = "expectation", _("Expectation")
    NEED = "need", _("Need")


class Priority(models.TextChoices):
    LOW = "low", _("Low")
    MEDIUM = "medium", _("Medium")
    HIGH = "high", _("High")
    CRITICAL = "critical", _("Critical")


class StakeholderStatus(models.TextChoices):
    ACTIVE = "active", _("Active")
    INACTIVE = "inactive", _("Inactive")


class ObjectiveCategory(models.TextChoices):
    CONFIDENTIALITY = "confidentiality", _("Confidentiality")
    INTEGRITY = "integrity", _("Integrity")
    AVAILABILITY = "availability", _("Availability")
    COMPLIANCE = "compliance", _("Compliance")
    OPERATIONAL = "operational", _("Operational")
    STRATEGIC = "strategic", _("Strategic")


class ObjectiveType(models.TextChoices):
    SECURITY = "security", _("Security")
    COMPLIANCE = "compliance", _("Compliance")
    BUSINESS = "business", _("Business")
    OTHER = "other", _("Other")


class MeasurementFrequency(models.TextChoices):
    DAILY = "daily", _("Daily")
    WEEKLY = "weekly", _("Weekly")
    MONTHLY = "monthly", _("Monthly")
    QUARTERLY = "quarterly", _("Quarterly")
    SEMI_ANNUAL = "semi_annual", _("Semi-annual")
    ANNUAL = "annual", _("Annual")


class ObjectiveStatus(models.TextChoices):
    DRAFT = "draft", _("Draft")
    ACTIVE = "active", _("Active")
    ACHIEVED = "achieved", _("Achieved")
    NOT_ACHIEVED = "not_achieved", _("Not achieved")
    CANCELLED = "cancelled", _("Cancelled")


class SwotQuadrant(models.TextChoices):
    STRENGTH = "strength", _("Strength")
    WEAKNESS = "weakness", _("Weakness")
    OPPORTUNITY = "opportunity", _("Opportunity")
    THREAT = "threat", _("Threat")


class SwotStrategyQuadrant(models.TextChoices):
    SO = "so", _("SO - Leverage")
    ST = "st", _("ST - Confront")
    WO = "wo", _("WO - Improve")
    WT = "wt", _("WT - Avoid")


class RoleType(models.TextChoices):
    GOVERNANCE = "governance", _("Governance")
    OPERATIONAL = "operational", _("Operational")
    SUPPORT = "support", _("Support")
    CONTROL = "control", _("Control")


class RoleStatus(models.TextChoices):
    ACTIVE = "active", _("Active")
    INACTIVE = "inactive", _("Inactive")


class RaciType(models.TextChoices):
    RESPONSIBLE = "responsible", _("Responsible (R)")
    ACCOUNTABLE = "accountable", _("Accountable (A)")
    CONSULTED = "consulted", _("Consulted (C)")
    INFORMED = "informed", _("Informed (I)")


class ActivityType(models.TextChoices):
    CORE_BUSINESS = "core_business", _("Core business")
    SUPPORT = "support", _("Support")
    MANAGEMENT = "management", _("Management")


class Criticality(models.TextChoices):
    LOW = "low", _("Low")
    MEDIUM = "medium", _("Medium")
    HIGH = "high", _("High")
    CRITICAL = "critical", _("Critical")


class ActivityStatus(models.TextChoices):
    ACTIVE = "active", _("Active")
    INACTIVE = "inactive", _("Inactive")
    PLANNED = "planned", _("Planned")


class IndicatorType(models.TextChoices):
    ORGANIZATIONAL = "organizational", _("Organizational")
    TECHNICAL = "technical", _("Technical")


class IndicatorFormat(models.TextChoices):
    NUMBER = "number", _("Number")
    BOOLEAN = "boolean", _("Boolean")


class CriticalThresholdOperator(models.TextChoices):
    BELOW = "below", _("Falls below")
    ABOVE = "above", _("Exceeds")
    IS_FALSE = "is_false", _("Is false")
    IS_TRUE = "is_true", _("Is true")


class CollectionMethod(models.TextChoices):
    MANUAL = "manual", _("Manual")
    API = "api", _("API")
    INTERNAL = "internal", _("Predefined Cairn")


class IndicatorStatus(models.TextChoices):
    ACTIVE = "active", _("Active")
    INACTIVE = "inactive", _("Inactive")
    DRAFT = "draft", _("Draft")


class PredefinedIndicatorSource(models.TextChoices):
    GLOBAL_COMPLIANCE_RATE = "global_compliance_rate", _("Global compliance rate")
    FRAMEWORK_COMPLIANCE_RATE = "framework_compliance_rate", _("Compliance rate by framework")
    OBJECTIVE_PROGRESS = "objective_progress", _("Objective progress rate")
    RISK_TREATMENT_RATE = "risk_treatment_rate", _("Risk treatment rate")
    APPROVED_SCOPES_RATE = "approved_scopes_rate", _("Approved scopes rate")
    MANDATORY_ROLES_COVERAGE = "mandatory_roles_coverage", _("Mandatory roles coverage rate")
    POLICIES_OVERDUE_REVIEW = "policies_overdue_review", _("Documents overdue for review")
    ACKNOWLEDGEMENT_RATE = "acknowledgement_rate", _("Document acknowledgement rate")
    CONTROL_EFFECTIVENESS_RATE = "control_effectiveness_rate", _("Control effectiveness rate")
    CONTROL_TESTS_OVERDUE = "control_tests_overdue", _("Control tests overdue")
    TRAINING_COMPLETION_RATE = "training_completion_rate", _("Training completion rate")
    COMPETENCY_COVERAGE = "competency_coverage", _("Competency coverage")
    PLANS_EXERCISED_ON_TIME = "plans_exercised_on_time", _("Continuity plans exercised on time")
    CRITICAL_ACTIVITIES_COVERED = "critical_activities_covered", _("Critical activities covered by a plan")


# Mapping: predefined source -> (format, unit)
PREDEFINED_SOURCE_FORMAT = {
    PredefinedIndicatorSource.GLOBAL_COMPLIANCE_RATE: ("number", "%"),
    PredefinedIndicatorSource.FRAMEWORK_COMPLIANCE_RATE: ("number", "%"),
    PredefinedIndicatorSource.OBJECTIVE_PROGRESS: ("number", "%"),
    PredefinedIndicatorSource.RISK_TREATMENT_RATE: ("number", "%"),
    PredefinedIndicatorSource.APPROVED_SCOPES_RATE: ("number", "%"),
    PredefinedIndicatorSource.MANDATORY_ROLES_COVERAGE: ("number", "%"),
    PredefinedIndicatorSource.POLICIES_OVERDUE_REVIEW: ("number", ""),
    PredefinedIndicatorSource.ACKNOWLEDGEMENT_RATE: ("number", "%"),
    PredefinedIndicatorSource.CONTROL_EFFECTIVENESS_RATE: ("number", "%"),
    PredefinedIndicatorSource.CONTROL_TESTS_OVERDUE: ("number", ""),
    PredefinedIndicatorSource.TRAINING_COMPLETION_RATE: ("number", "%"),
    PredefinedIndicatorSource.COMPETENCY_COVERAGE: ("number", "%"),
    PredefinedIndicatorSource.PLANS_EXERCISED_ON_TIME: ("number", "%"),
    PredefinedIndicatorSource.CRITICAL_ACTIVITIES_COVERED: ("number", "%"),
}


class SiteType(models.TextChoices):
    HEADQUARTERS = "headquarters", _("Headquarters")
    OFFICE = "office", _("Office")
    FACTORY = "factory", _("Factory")
    WAREHOUSE = "warehouse", _("Warehouse")
    DATACENTER = "datacenter", _("Datacenter")
    REMOTE = "remote", _("Remote site")
    OTHER = "other", _("Other")


# ── Stakeholder feedback (ISO 27001:2022 clause 9.3.2.e) ──

class FeedbackChannel(models.TextChoices):
    SURVEY = "survey", _("Survey")
    MEETING = "meeting", _("Meeting")
    COMPLAINT = "complaint", _("Complaint")
    EMAIL = "email", _("Email")
    AUDIT = "audit", pgettext_lazy("feedback channel", "Audit")
    INCIDENT = "incident", _("Incident")
    OTHER = "other", pgettext_lazy("feedback channel", "Other")


class FeedbackSentiment(models.TextChoices):
    POSITIVE = "positive", _("Positive")
    NEUTRAL = "neutral", _("Neutral")
    NEGATIVE = "negative", _("Negative")
    MIXED = "mixed", _("Mixed")


class FeedbackSeverity(models.TextChoices):
    LOW = "low", pgettext_lazy("feedback severity", "Low")
    MEDIUM = "medium", pgettext_lazy("feedback severity", "Medium")
    HIGH = "high", pgettext_lazy("feedback severity", "High")
    CRITICAL = "critical", pgettext_lazy("feedback severity", "Critical")


class FeedbackStatus(models.TextChoices):
    NEW = "new", _("New")
    UNDER_REVIEW = "under_review", pgettext_lazy("feedback status", "Under review")
    ADDRESSED = "addressed", _("Addressed")
    CLOSED = "closed", pgettext_lazy("feedback status", "Closed")
