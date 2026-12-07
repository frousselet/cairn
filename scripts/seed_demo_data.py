# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Seed the dev database with fictional demo data for Voltara Energy.

Voltara Energy is an imaginary mid-size European renewable energy operator
(wind, solar, hydro) headquartered in Lyon. The dataset covers every module
so the dashboard, calendar and list views look realistic for screenshots.

Run inside the web container:
    docker compose exec -T web python manage.py shell -c "exec(open('scripts/seed_demo_data.py').read())"
"""

from datetime import timedelta
from decimal import Decimal
from urllib.parse import quote

from django.db import transaction
from django.utils import timezone

from accounts.models import CompanySettings, Group, Notification, Permission, User
from assets.models import (
    AssetDependency,
    AssetGroup,
    AssetValuation,
    Certificate,
    Contract,
    EssentialAsset,
    SiteAssetDependency,
    SiteSupplierDependency,
    Supplier,
    SupplierDependency,
    SupplierRequirement,
    SupplierRequirementReview,
    SupplierSubprocessor,
    SupplierType,
    SupplierTypeRequirement,
    SupportAsset,
)
from assets.services.spof_detection import SpofDetector
from compliance.constants import COMPLIANCE_LEVEL_DEFAULTS, EffectivenessVerdict
from compliance.models import (
    ActionPlanComment,
    ComplianceActionPlan,
    ComplianceAssessment,
    Finding,
    Framework,
    Requirement,
    RequirementMapping,
    Section,
)
from context.constants import Criticality
from context.models import (
    Activity,
    Indicator,
    IndicatorMeasurement,
    Issue,
    Objective,
    Responsibility,
    Role,
    Scope,
    Site,
    Stakeholder,
    StakeholderExpectation,
    StakeholderFeedback,
    SwotAnalysis,
    SwotItem,
    SwotStrategy,
    Tag,
)
from documents.constants import (
    CAMPAIGN_CLOSED,
    CAMPAIGN_RUNNING,
    POLICY_ACTIVE,
    POLICY_DRAFT,
    VERSION_IN_FORCE,
    VERSION_IN_REVIEW,
    VERSION_SUPERSEDED,
    AcknowledgementChannel,
    AcknowledgementStatus,
    DocumentType,
)
from training.models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment
from documents.models import (
    AcknowledgementCampaign,
    Policy,
    PolicyAcknowledgement,
    PolicyVersion,
)
from incidents.constants import (
    Art34Ground,
    AuthorityType,
    ClockAnchor,
    ControllerRole,
    CustodyAction,
    DetectionSource,
    EvidenceType,
    FilingOutcome,
    HashAlgorithm,
    NotificationChannel,
    NotificationRecipientKind,
    NotificationRegime,
    ResponseActionStatus,
    ResponseActionType,
    RootCauseMethod,
    SecurityEventClass,
    TimelineEntryKind,
    TrafficLightProtocol,
)
from incidents.models import (
    EvidenceCustodyEvent,
    Incident,
    IncidentEvidence,
    IncidentNotification,
    IncidentResponseAction,
    IncidentResponsePlan,
    IncidentTimelineEntry,
    NotificationFiling,
    PersonalDataBreach,
    PostIncidentReview,
    ReportingAuthority,
    ReportingObligationTemplate,
    SecurityEvent,
)

# Lifecycle step codes are imported, never spelled out (RG-INC-37) : each of
# these names is resolved by its own model against `incidents/constants.py` at
# import time, so a renamed step breaks the seed loudly instead of silently
# parking a demo row on a step that no longer exists.
from incidents.models.breach import (
    STEP_CONFIRMED as BREACH_STEP_CONFIRMED,
    STEP_DOCUMENTED as BREACH_STEP_DOCUMENTED,
)
from incidents.models.evidence import (
    STEP_ANALYSED as EVIDENCE_STEP_ANALYSED,
    STEP_COLLECTED as EVIDENCE_STEP_COLLECTED,
    STEP_RETAINED as EVIDENCE_STEP_RETAINED,
    STEP_SECURED as EVIDENCE_STEP_SECURED,
)
from incidents.models.incident import (
    STEP_CLOSED as INCIDENT_STEP_CLOSED,
    STEP_CONTAINED as INCIDENT_STEP_CONTAINED,
    STEP_ERADICATED as INCIDENT_STEP_ERADICATED,
    STEP_INVESTIGATING as INCIDENT_STEP_INVESTIGATING,
    STEP_POST_INCIDENT_REVIEW as INCIDENT_STEP_PIR,
    STEP_RECOVERED as INCIDENT_STEP_RECOVERED,
    STEP_TRIAGED as INCIDENT_STEP_TRIAGED,
)
from incidents.models.notification import (
    ObligationSource,
    STEP_ACKNOWLEDGED as NOTIFICATION_STEP_ACKNOWLEDGED,
    STEP_ASSESSED as NOTIFICATION_STEP_ASSESSED,
    STEP_DRAFTED as NOTIFICATION_STEP_DRAFTED,
    STEP_NOT_REQUIRED as NOTIFICATION_STEP_NOT_REQUIRED,
    STEP_REQUIRED as NOTIFICATION_STEP_REQUIRED,
)
from incidents.models.review import (
    STEP_APPROVED as REVIEW_STEP_APPROVED,
    STEP_EFFECTIVENESS_VERIFIED as REVIEW_STEP_VERIFIED,
    STEP_IN_PROGRESS as REVIEW_STEP_IN_PROGRESS,
    STEP_SUBMITTED as REVIEW_STEP_SUBMITTED,
)
from incidents.models.security_event import (
    STEP_DISCARDED as EVENT_STEP_DISCARDED,
    STEP_UNDER_ASSESSMENT as EVENT_STEP_UNDER_ASSESSMENT,
)
from reports.models.management_review import (
    IsmsChange,
    ManagementReview,
    ManagementReviewDecision,
    ManagementReviewParticipant,
)
from risks.constants import ThreatCategory
from risks.models import (
    AttackPathStep,
    AttackTechnique,
    BaselineGap,
    EcosystemStakeholder,
    FearedEvent,
    ISO27005Risk,
    MitreAttackTechnique,
    OperationalScenario,
    Risk,
    RiskAcceptance,
    RiskAssessment,
    RiskCriteria,
    RiskLevel,
    RiskSource,
    RiskSourceObjectivePair,
    RiskTreatmentPlan,
    ScaleLevel,
    StrategicScenario,
    TargetedObjective,
    Threat,
    TreatmentAction,
    Vulnerability,
)
from trust_center.constants import DocumentAccess, PublicationState
from trust_center.models import (
    DocumentRequest,
    TrustCenterCertification,
    TrustCenterDocument,
    TrustCenterMeasure,
    TrustCenterSettings,
    TrustCenterSubprocessor,
)

import hashlib
import json
import os as _os
import random as _random

from django.core.files.base import ContentFile


# Resolve the auxiliary data files relative to a base dir when one is injected
# (the onboarding runner passes ``SEED_BASE_DIR`` so the script works regardless
# of the process working directory). The shell/CLI path keeps the historical
# working-directory-relative behaviour.
_SEED_BASE = globals().get("SEED_BASE_DIR", "")


def _seed_path(rel):
    return _os.path.join(_SEED_BASE, rel) if _SEED_BASE else rel


TBL = {}
exec(open(_seed_path("scripts/seed_demo_tables.py")).read(), TBL)

# Bulk demo content (50+ items per category) generated for Voltara Energy and
# stored as data so this script stays readable. Consumed by the bulk-volume
# section, which wires the foreign keys to the curated objects.
BULK = json.load(open(_seed_path("scripts/seed_bulk_data.json")))
RNG = _random.Random(20260625)  # deterministic sampling for reproducible seeds

NOW = timezone.now()
TODAY = timezone.localdate()  # the business day, not the UTC day
PASSWORD = "VoltaraDemo!2026"


# All demo dates are derived from TODAY so the dataset never goes stale: audits
# stay completed and in the past, contracts keep realistic horizons, and
# upcoming reviews stay in the near future regardless of when the seed is run.
def days_ago(n):
    return TODAY - timedelta(days=n)


def days_ahead(n):
    return TODAY + timedelta(days=n)


def months_ago(n):
    return TODAY - timedelta(days=round(30.4 * n))


def months_ahead(n):
    return TODAY + timedelta(days=round(30.4 * n))


def years_ago(n):
    return TODAY - timedelta(days=round(365.25 * n))


def years_ahead(n):
    return TODAY + timedelta(days=round(365.25 * n))


def semester_label(d):
    """`H1 YYYY` / `H2 YYYY` for a date, for management-review titles."""
    return f"H{1 if d.month <= 6 else 2} {d.year}"


# Real city coordinates per country so every supplier hero map renders a marker
# at a plausible location on a fresh seed. The supplier map uses the stored
# latitude/longitude first and only falls back to geocoding the address text, so
# seeding both keeps the maps working offline and pin-accurate.
SUPPLIER_CITIES = {
    "France": ("Paris", 48.8566, 2.3522),
    "Germany": ("Berlin", 52.5200, 13.4050),
    "Netherlands": ("Amsterdam", 52.3676, 4.9041),
    "Ireland": ("Dublin", 53.3498, -6.2603),
    "Spain": ("Madrid", 40.4168, -3.7038),
    "Sweden": ("Stockholm", 59.3293, 18.0686),
    "Switzerland": ("Zurich", 47.3769, 8.5417),
    "Austria": ("Vienna", 48.2082, 16.3738),
    "Denmark": ("Copenhagen", 55.6761, 12.5683),
    "Norway": ("Oslo", 59.9139, 10.7522),
    "Finland": ("Helsinki", 60.1699, 24.9384),
}


def supplier_location(country):
    """A plausible (address, latitude, longitude) for a supplier in `country`.

    The street is generated; the city and base coordinates are real, with a
    small jitter so markers do not all stack on the exact city centre.
    """
    city, lat, lon = SUPPLIER_CITIES.get(country, SUPPLIER_CITIES["France"])
    street = RNG.choice([
        "Innovation Avenue", "Technology Park", "Business Center", "Commerce Square",
        "Industrial Estate", "Office Quarter", "Enterprise Way", "Market Street",
    ])
    address = f"{RNG.randint(1, 200)} {street}, {city}, {country}"
    return (
        address,
        round(lat + RNG.uniform(-0.04, 0.04), 6),
        round(lon + RNG.uniform(-0.04, 0.04), 6),
    )


def approved(user):
    """Kwargs marking a default-lifecycle object as validated."""
    return {
        "created_by": user,
    }


def put_in_force(obj, user, comment=None):
    """Walk a row to the nearest step of its lifecycle that counts in reports.

    Catalogue entities have to be *in force* to do anything :
    `ReportingAuthority.usable()` and `ReportingObligationTemplate.in_force()`
    both read `reportable()`, so a row left in draft generates nothing and is
    invisible to every report. The route is read off the registered lifecycle
    rather than named here (no state literal), archived steps are never walked
    through, and each hop is a real `transition_to()` so the row carries the
    `core.LifecycleEvent` trail an auditor reads. Assigning `workflow_state`
    would produce the same column value and no trail at all.
    """
    from collections import deque

    lifecycle = obj.get_lifecycle()
    start = obj.workflow_state or lifecycle.initial_step.code
    targets = lifecycle.reportable_step_codes
    queue = deque([(start, [])])
    seen = {start}
    path = None
    while queue and path is None:
        code, walked = queue.popleft()
        if walked and code in targets:
            path = walked
            break
        for transition in lifecycle.transitions_from(code):
            if transition.target in seen or lifecycle.step(transition.target).is_archived:
                continue
            seen.add(transition.target)
            queue.append((transition.target, walked + [transition]))
    if path is None:
        raise RuntimeError(
            f"Lifecycle '{lifecycle.name}' offers no route from '{start}' to a "
            "step that counts in reports."
        )
    for transition in path:
        obj.transition_to(
            transition.target, user,
            comment=comment if transition.requires_comment or comment else None,
            enforce_permission=False,
        )
    return obj


# States the demo dataset ends on, per model. Most rows are created through
# ``approved()``, which sets ``created_by`` and nothing else, so without this
# pass every default-lifecycle row stays in ``draft`` : counted in no report,
# linkable from nothing, invisible on the dashboard. The demo then looks empty
# exactly where it should look busiest, and the overall compliance rate reads 0%
# because a draft framework is not a framework anyone is measured against.
#
# A register that is entirely validated is as unrealistic as one entirely in
# draft, so each entry below is a spread rather than a single state. Shares are
# relative counts within one cycle of the pattern.
LIFECYCLE_SPREAD = [
    # A framework, its sections and its requirements are what compliance is
    # measured against : a draft one would make the whole module read as zero.
    ("compliance.Framework", [("validated", 1)]),
    ("compliance.Requirement", [("validated", 1)]),
    # Context registers : settled, with a live minority still being worked on.
    ("context.Issue", [("validated", 8), ("pending", 1), ("draft", 1)]),
    ("context.Stakeholder", [("validated", 8), ("pending", 1), ("draft", 1)]),
    ("context.Objective", [("validated", 9), ("pending", 1)]),
    ("context.Role", [("validated", 9), ("draft", 1)]),
    ("context.Activity", [("validated", 8), ("pending", 1), ("draft", 1)]),
    ("context.Indicator", [("validated", 9), ("pending", 1)]),
    ("context.SwotAnalysis", [("validated", 7), ("draft", 2)]),
    ("context.StakeholderFeedback", [("validated", 2), ("pending", 1), ("draft", 1)]),
    # Catalogues : mostly in force, a few entries awaiting review, which is what
    # a maintained catalogue actually looks like.
    ("risks.Threat", [("validated", 8), ("pending", 1), ("draft", 1)]),
    ("risks.ISO27005Risk", [("validated", 8), ("pending", 1), ("draft", 1)]),
    ("risks.RiskCriteria", [("validated", 1)]),
    ("assets.AssetGroup", [("validated", 1)]),
    # EBIOS RM workshop outputs, validated as each workshop closes.
    ("risks.FearedEvent", [("validated", 1)]),
    ("risks.RiskSource", [("validated", 1)]),
    ("risks.TargetedObjective", [("validated", 1)]),
    ("risks.RiskSourceObjectivePair", [("validated", 1)]),
    ("risks.StrategicScenario", [("validated", 1)]),
    ("risks.AttackPathStep", [("validated", 1)]),
    ("risks.EcosystemStakeholder", [("validated", 1)]),
    # The summary of workshop 5 is being written while workshop 4 goes on.
    ("risks.EbiosSummary", [("in_progress", 1)]),
    # Suppliers run their own lifecycle: a register in the middle of its
    # assessment campaign, not one where every third party is already cleared.
    ("assets.Supplier", [
        ("compliant", 6), ("evaluation", 3), ("risk_questionnaire", 2),
        ("integration", 2), ("compensatory_measures", 1), ("non_compliant", 1),
    ]),
]

# How many rows per model are walked through their real transitions rather than
# assigned in bulk. Those carry a `core.LifecycleEvent` trail, so the History tab
# of a demo record is not empty; the rest are assigned directly because walking
# seven hundred rows would add minutes to the first-run sample data load.
WALKED_PER_MODEL = 2


def _spread_lifecycle_states(user):
    """Give every register a realistic spread of lifecycle states.

    Deterministic : rows are ordered by creation and assigned by position in the
    pattern, never at random, so two runs of the seed produce the same dataset
    and a documentation screenshot pass is reproducible.
    """
    from django.apps import apps

    from core.lifecycle import resolve_lifecycle

    for label, distribution in LIFECYCLE_SPREAD:
        model = apps.get_model(label)

        # Fail here, naming the model, rather than several hundred rows later
        # inside an .update() whose traceback says only "has no field named".
        if not any(f.name == "workflow_state" for f in model._meta.get_fields()):
            raise RuntimeError(
                f"{label} runs no lifecycle, so it has no state to spread. "
                "Remove it from LIFECYCLE_SPREAD."
            )
        known = {step.code for step in resolve_lifecycle(model).steps}
        unknown = [state for state, _ in distribution if state not in known]
        if unknown:
            raise RuntimeError(
                f"{label} has no step {', '.join(repr(u) for u in unknown)} : "
                f"its lifecycle offers {sorted(known)}."
            )

        rows = list(model.objects.order_by("created_at", "pk"))
        if not rows:
            continue

        # A few rows get the real transition trail an auditor would read.
        walked = 0
        for obj in rows[:WALKED_PER_MODEL]:
            try:
                put_in_force(obj, user)
            except Exception:
                break
            walked += 1

        pattern = [state for state, share in distribution for _ in range(share)]
        buckets = {}
        for index, obj in enumerate(rows[walked:]):
            buckets.setdefault(pattern[index % len(pattern)], []).append(obj.pk)
        for state, pks in buckets.items():
            model.objects.filter(pk__in=pks).update(workflow_state=state)


def _refresh_internal_indicators(user):
    """Re-measure the platform-computed indicators once the states are final.

    An indicator whose ``internal_source`` is set reads the live register
    (overall compliance, objective progress, ...). They are created early in the
    seed, while every row is still in draft, so their series would otherwise sit
    at a flat zero next to a dashboard reporting the real rate : the KPI tile and
    the widget beside it would contradict each other on the same screen.

    The historical points are rebased on the current value rather than dropped,
    so the sparkline still shows the gentle climb the seed intends.
    """
    from context.models import Indicator, IndicatorMeasurement

    for indicator in (Indicator.objects
                      .filter(is_internal=True)
                      .exclude(internal_source="")):
        value = indicator.compute_internal_value()
        if value is None:
            continue
        value = float(value)
        indicator.measurements.all().delete()
        for offset, delta in [(120, -9), (90, -6), (60, -4), (30, -2)]:
            IndicatorMeasurement.objects.create(
                indicator=indicator, value=str(round(max(0.0, value + delta), 1)),
                recorded_at=NOW - timedelta(days=offset), recorded_by=user,
            )
        indicator.record_measurement(str(round(value, 1)), recorded_by=user)


def _seed_compliance_snapshots():
    """Thirty days of compliance snapshots, ending on today's real rate.

    The trend of the overall compliance is drawn from one snapshot per
    framework and day. A fresh instance has only today's; the demo shows a
    month of history climbing to the rate the seeded assessments give, with
    a few days missing (a day without snapshot has no point), and one
    framework slipping back while the others climb, so the dashboard shows a real movement.
    """
    from compliance.models import FrameworkComplianceSnapshot
    from compliance.services import (
        active_frameworks_for_scoring,
        annotate_compliance_segments,
        record_compliance_snapshots,
    )

    frameworks = annotate_compliance_segments(list(active_frameworks_for_scoring()))
    record_compliance_snapshots(frameworks)
    rows = []
    for index, fw in enumerate(frameworks):
        current = int(fw.computed_compliance or 0)
        slope = -1 if index == 1 else 1  # one framework slips back
        for offset in range(29, 0, -1):
            if offset % 7 == 3:
                continue  # a few days nobody recorded
            drift = slope * round(offset * 8 / 29)
            rows.append(FrameworkComplianceSnapshot(
                framework_id=fw.pk, day=timezone.localdate() - timedelta(days=offset),
                compliance=max(0, min(100, current - drift)), requirement_count=fw.req_count or 0,
            ))
    FrameworkComplianceSnapshot.objects.bulk_create(rows, ignore_conflicts=True)


# Progress reporting. When the onboarding runner exec()s this script it injects a
# ``SEED_PROGRESS`` callable in the namespace; each phase then both prints (for
# the CLI/shell path) and reports its label to the live progress bar. Outside the
# runner ``SEED_PROGRESS`` is absent and ``_phase`` is a plain print.
_report = globals().get("SEED_PROGRESS")


def _phase(label):
    print(label)
    if _report:
        _report(label)


with transaction.atomic():
    # ------------------------------------------------------------------ users
    _phase("Users and groups...")
    elise = User.objects.create_superuser(
        email="elise.moreau@voltara.example", password=PASSWORD,
        first_name="Elise", last_name="Moreau",
    )
    elise.job_title = "Chief Information Security Officer"
    elise.department = "Security"
    elise.language = "en"
    elise.save()

    def mk_user(email, first, last, job, dept, creator=None):
        u = User.objects.create_user(
            email=email, password=PASSWORD, first_name=first, last_name=last,
            job_title=job, department=dept, language="en",
            created_by=creator or elise,
        )
        return u

    david = mk_user("david.morel@voltara.example", "David", "Morel", "Chief Information Officer", "IT")
    marc = mk_user("marc.lefevre@voltara.example", "Marc", "Lefevre", "IT Operations Manager", "IT")
    amelia = mk_user("amelia.rossi@voltara.example", "Amelia", "Rossi", "Data Protection Officer", "Legal")
    thomas = mk_user("thomas.barre@voltara.example", "Thomas", "Barre", "OT & SCADA Manager", "Industrial Operations")
    ines = mk_user("ines.dubois@voltara.example", "Ines", "Dubois", "Compliance Officer", "Security")
    julien = mk_user("julien.petit@voltara.example", "Julien", "Petit", "Risk Analyst", "Security")
    sofia = mk_user("sofia.lindqvist@voltara.example", "Sofia", "Lindqvist", "Internal Auditor", "Audit")

    Group.objects.get(name="Administrateur").users.add(david)
    rssi_dpo = Group.objects.get(name="RSSI / DPO")
    rssi_dpo.users.add(elise, amelia)
    Group.objects.get(name="Contributeur").users.add(marc, thomas, ines, julien)
    auditors = Group.objects.get(name="Auditeur")
    auditors.users.add(sofia)

    # Single sign-on : the auditors' group follows the group of the identity
    # provider, and Sofia signs in through it (her identity there, set at her
    # first sign-in, is what finds her account).
    auditors.identity_provider_groups = ["grc-auditors"]
    auditors.save(update_fields=["identity_provider_groups", "updated_at"])
    sofia.identity_provider = "https://login.voltara.example/realms/voltara"
    sofia.external_id = "5f0c1d2e-8a47-4f3b-9c61-2d7e4b9a0c15"
    sofia.save(update_fields=["identity_provider", "external_id", "updated_at"])

    # Let the RSSI (Elise) preserve legacy created_at/updated_at during MCP bulk
    # imports. Elise is also a superuser, so this makes the capability explicit
    # at the role level (and grants it to the other RSSI/DPO members).
    override_perm = Permission.objects.filter(
        codename="system.data_import.override_dates"
    ).first()
    if override_perm:
        rssi_dpo.permissions.add(override_perm)

    cs = CompanySettings.get()
    cs.name = "Voltara Energy"
    cs.address = "18 quai Rambaud\n69002 Lyon, France"
    cs.save()

    # ------------------------------------------------------------------- tags
    _phase("Tags...")
    tag_scada = Tag.objects.create(name="SCADA", color="#b45309")
    tag_gdpr = Tag.objects.create(name="GDPR", color="#1E3A8A")
    tag_nis2 = Tag.objects.create(name="NIS2", color="#0e7490")
    tag_cloud = Tag.objects.create(name="Cloud", color="#475569")
    tag_critical = Tag.objects.create(name="Critical infrastructure", color="#b91c1c")
    tag_thirdparty = Tag.objects.create(name="Third party", color="#6d28d9")

    # ----------------------------------------------------------------- scopes
    _phase("Scopes and sites...")
    scope_group = Scope.objects.create(
        name="Voltara Group",
        description="Group-wide information security management system covering corporate IT, industrial operations and customer services.",
        boundaries="All entities operating under the Voltara Energy brand in France.",
        geographic_scope="France",
        organizational_scope="All departments",
        icon="bi-buildings",
        effective_date=months_ago(18),
        review_date=days_ahead(17),
        workflow_state="in_force",
        **approved(elise),
    )
    scope_group.managers.set([elise])
    scope_group.tags.set([tag_critical])

    scope_it = Scope.objects.create(
        name="Corporate IT",
        description="Corporate information systems: ERP, collaboration, customer portal and end-user computing.",
        boundaries="Industrial control networks are left out : they belong to the Industrial Operations scope.",
        justification_exclusions="The OT networks are segregated and run under their own scope and their own manager.",
        technical_scope="ERP, collaboration suite, customer portal, workstations and the corporate network.",
        parent_scope=scope_group,
        icon="bi-pc-display",
        review_date=days_ahead(120),
        effective_date=months_ago(18),
        workflow_state="in_force",
        **approved(elise),
    )
    scope_it.managers.set([marc])

    scope_ot = Scope.objects.create(
        name="Industrial Operations (OT)",
        description="Industrial control systems for the wind, solar and hydro production fleet: SCADA, PLCs, historian.",
        boundaries="Corporate IT and the customer portal are left out. No production site is excluded.",
        geographic_scope="The wind, solar and hydro production sites in France.",
        technical_scope="SCADA, PLCs, the historian and the industrial networks.",
        parent_scope=scope_group,
        icon="bi-lightning-charge",
        review_date=days_ahead(200),
        effective_date=months_ago(18),
        workflow_state="in_force",
        **approved(elise),
    )
    scope_ot.managers.set([thomas])
    scope_ot.tags.set([tag_scada, tag_critical])

    scope_cust = Scope.objects.create(
        name="Customer Services",
        description="Customer-facing processes: contracting, billing, support and the self-service portal.",
        boundaries="No exclusion : every customer-facing process is covered.",
        organizational_scope="Customer relations, billing and the support desk.",
        parent_scope=scope_group,
        icon="bi-people",
        review_date=days_ahead(260),
        effective_date=months_ago(13),
        workflow_state="in_force",
        **approved(elise),
    )
    scope_cust.managers.set([ines])

    # Submitted for validation : it says where it stops and who answers for
    # it, which is what a scope needs to be submitted. Its sites and its next
    # review are still to come, so its page lists them as advised
    # (core/completeness.py).
    scope_rnd = Scope.objects.create(
        name="R&D Innovation Lab",
        description="Experimental perimeter for grid storage and forecasting research projects.",
        boundaries="Production systems are left out : the lab works on copies of the data, on its own network.",
        organizational_scope="The research and innovation team.",
        parent_scope=scope_group,
        icon="bi-lightbulb",
        workflow_state="validation",
        created_by=marc,
    )
    scope_rnd.managers.set([marc])
    all_scopes = [scope_group, scope_it, scope_ot, scope_cust]

    # Sites run the operational lifecycle (core.lifecycle "site"): most are
    # in service, one is under periodic review and the newest plant is still
    # being commissioned - so the dataset exercises several lifecycle steps.
    site_hq = Site.objects.create(
        name="Lyon HQ", type="headquarters", workflow_state="operational",
        address="18 quai Rambaud, 69002 Lyon, France", **approved(elise),
    )
    site_dc = Site.objects.create(
        name="Roubaix Datacenter", type="datacenter", workflow_state="operational",
        address="Parc des Moulins, 59100 Roubaix, France",
        description="Colocation datacenter hosting production IT workloads.", **approved(elise),
    )
    site_wind = Site.objects.create(
        name="Normandy Wind Farm", type="factory", workflow_state="review",
        address="Plateau du Neubourg, 27110 Le Neubourg, France",
        description="48-turbine onshore wind farm with local control room.", **approved(elise),
    )
    site_solar = Site.objects.create(
        name="Provence Solar Plant", type="factory", workflow_state="commissioning",
        address="Route de la Durance, 04100 Manosque, France", **approved(elise),
    )
    site_hydro = Site.objects.create(
        name="Alpine Hydro Station", type="factory", workflow_state="operational",
        address="Vallee de la Romanche, 38220 Livet-et-Gavet, France", **approved(elise),
    )
    site_office = Site.objects.create(
        name="Bordeaux Regional Office", type="office", workflow_state="operational",
        address="12 cours du Medoc, 33300 Bordeaux, France", **approved(elise),
    )
    all_sites = [site_hq, site_dc, site_wind, site_solar, site_hydro, site_office]
    for s in all_sites:
        s.scopes.set([scope_group])
    site_wind.scopes.add(scope_ot)
    site_solar.scopes.add(scope_ot)
    site_hydro.scopes.add(scope_ot)
    site_dc.scopes.add(scope_it)
    scope_group.included_sites.set(all_sites)
    scope_ot.included_sites.set([site_wind, site_solar, site_hydro])
    scope_it.included_sites.set([site_hq, site_dc, site_office])

    # ------------------------------------------------------------ stakeholders
    _phase("Stakeholders, issues, expectations...")
    sh_regulator = Stakeholder.objects.create(
        name="Energy Regulatory Commission", type="external", category="regulators",
        description="National regulator overseeing energy market operators.",
        influence_level="high", interest_level="high",
        contact_email="contact@regulator.example", **approved(elise),
    )
    sh_anssi = Stakeholder.objects.create(
        name="National Cybersecurity Agency", type="external", category="regulators",
        description="NIS2 competent authority for essential entities.",
        influence_level="high", interest_level="medium", **approved(elise),
    )
    sh_grid = Stakeholder.objects.create(
        name="National Grid Operator", type="external", category="partners",
        description="Transmission system operator; real-time interconnection with dispatch.",
        influence_level="high", interest_level="high", **approved(elise),
    )
    sh_customers = Stakeholder.objects.create(
        name="Industrial Customers", type="external", category="customers",
        description="B2B customers under long-term power purchase agreements.",
        influence_level="medium", interest_level="high", **approved(elise),
    )
    sh_employees = Stakeholder.objects.create(
        name="Employees & Works Council", type="internal", category="employees",
        influence_level="medium", interest_level="medium", **approved(elise),
    )
    sh_excom = Stakeholder.objects.create(
        name="Executive Committee", type="internal", category="executive_management",
        influence_level="high", interest_level="high", **approved(elise),
    )
    sh_insurer = Stakeholder.objects.create(
        name="Cyber Insurance Provider", type="external", category="insurers",
        influence_level="medium", interest_level="medium", **approved(elise),
    )
    for sh in [sh_regulator, sh_anssi, sh_grid, sh_customers, sh_employees, sh_excom, sh_insurer]:
        sh.scopes.set([scope_group])

    StakeholderExpectation.objects.create(
        stakeholder=sh_anssi, type="requirement", priority="critical",
        description="Significant incidents reported within 24 hours (NIS2 early warning).",
    )
    StakeholderExpectation.objects.create(
        stakeholder=sh_customers, type="expectation", priority="high",
        description="99.9% availability of contracted energy delivery and customer portal.",
    )
    StakeholderExpectation.objects.create(
        stakeholder=sh_insurer, type="requirement", priority="high",
        description="Multi-factor authentication enforced on all remote and privileged access.",
    )
    StakeholderExpectation.objects.create(
        stakeholder=sh_excom, type="requirement", priority="critical",
        description="ISO/IEC 27001 certification obtained within the next 12 months.",
    )

    issue_nis2 = Issue.objects.create(
        name="NIS2 enforcement deadline", type="external", category="regulatory",
        description="Voltara qualifies as an essential entity; full compliance evidence is expected at the next supervision cycle.",
        impact_level="critical", trend="degrading", status="active",
        source="Legal watch", review_date=months_ahead(2), **approved(elise),
    )
    issue_ransomware = Issue.objects.create(
        name="Ransomware wave targeting energy operators", type="external", category="technological",
        description="Sector CERT reports a sustained increase in ransomware intrusions affecting European utilities.",
        impact_level="high", trend="degrading", status="active", **approved(elise),
    )
    issue_market = Issue.objects.create(
        name="Energy market price volatility", type="external", category="economic",
        impact_level="medium", trend="stable", status="monitored", **approved(elise),
    )
    issue_scada = Issue.objects.create(
        name="Aging SCADA infrastructure", type="internal", category="technical",
        description="Part of the supervision stack runs on systems close to end of support.",
        impact_level="high", trend="stable", status="active", **approved(elise),
    )
    issue_talent = Issue.objects.create(
        name="Cybersecurity talent shortage", type="internal", category="human_resources",
        impact_level="medium", trend="degrading", status="active", **approved(elise),
    )
    issue_esg = Issue.objects.create(
        name="Climate commitments and ESG reporting", type="external", category="environmental",
        impact_level="medium", trend="improving", status="monitored", **approved(elise),
    )
    for i in [issue_nis2, issue_ransomware, issue_market, issue_scada, issue_talent, issue_esg]:
        i.scopes.set([scope_group])
    issue_nis2.related_stakeholders.set([sh_anssi, sh_regulator])
    issue_ransomware.related_stakeholders.set([sh_insurer])
    issue_scada.related_stakeholders.set([sh_grid])

    # What stakeholders told Voltara about its security (ISO 27001 clause
    # 9.3.2.e) : received, assessed, and for most of them handled.
    expectation_customers = StakeholderExpectation.objects.get(stakeholder=sh_customers)
    expectation_insurer = StakeholderExpectation.objects.get(stakeholder=sh_insurer)
    fb_outage = StakeholderFeedback.objects.create(
        stakeholder=sh_customers, channel="complaint", received_date=days_ago(40),
        subject="Late notice of the planned portal outage",
        content="Two industrial customers learned of the weekend maintenance of the customer portal the day before, too late to plan their own operations.",
        sentiment="negative", severity="medium", status="addressed",
        response="Maintenance windows are now announced ten working days ahead on the portal and by email; the change management procedure was updated accordingly.",
        **approved(elise),
    )
    fb_outage.linked_expectations.set([expectation_customers])
    fb_survey = StakeholderFeedback.objects.create(
        stakeholder=sh_customers, channel="survey", received_date=days_ago(75),
        subject="Annual customer security survey",
        content="Customers rate the incident communication as clear, and ask for a yearly summary of the security measures in place.",
        sentiment="mixed", severity="low", status="closed",
        response="A yearly security summary is published in the Trust Center from this year on.",
        **approved(elise),
    )
    fb_mfa = StakeholderFeedback.objects.create(
        stakeholder=sh_insurer, channel="audit", received_date=days_ago(20),
        subject="MFA gaps found during the renewal questionnaire",
        content="The insurer noted that two remote maintenance accounts of the plants were not protected by multi-factor authentication.",
        sentiment="negative", severity="high", status="under_review",
        **approved(elise),
    )
    fb_mfa.linked_issues.set([issue_ransomware])
    fb_mfa.linked_expectations.set([expectation_insurer])
    fb_staff = StakeholderFeedback.objects.create(
        stakeholder=sh_employees, channel="meeting", received_date=days_ago(5),
        subject="Phishing drills seen as too frequent",
        content="The works council relayed that monthly phishing drills feel like a trap; staff ask for more training and fewer tests.",
        sentiment="negative", status="new",
        **approved(elise),
    )
    for fb in [fb_outage, fb_survey, fb_mfa, fb_staff]:
        fb.scopes.set([scope_group])

    # --------------------------------------------------------------- objectives
    _phase("Objectives, SWOT, roles, activities...")
    obj_iso = Objective.objects.create(
        name="Achieve ISO/IEC 27001 certification", category="compliance", type="compliance",
        description="Pass the stage 1 and stage 2 certification audits on the group ISMS scope.",
        owner=elise, status="active", target_value="100", current_value="72", unit="%",
        measurement_frequency="quarterly", progress_percentage=72,
        target_date=months_ahead(6), review_date=days_ago(3), **approved(elise),
    )
    obj_phishing = Objective.objects.create(
        name="Phishing click rate below 5%", category="confidentiality", type="security",
        owner=elise, status="active", target_value="5", current_value="4.8", unit="%",
        measurement_frequency="monthly", progress_percentage=85,
        target_date=months_ahead(6), **approved(elise),
    )
    obj_mfa = Objective.objects.create(
        name="100% MFA coverage on privileged access", category="confidentiality", type="security",
        owner=marc, status="active", target_value="100", current_value="97", unit="%",
        measurement_frequency="monthly", progress_percentage=97,
        target_date=months_ahead(3), **approved(elise),
    )
    obj_scada = Objective.objects.create(
        name="SCADA availability at 99.95%", category="availability", type="business",
        owner=thomas, status="active", target_value="99.95", current_value="99.91", unit="%",
        measurement_frequency="monthly", progress_percentage=90,
        target_date=months_ahead(6), **approved(elise),
    )
    obj_nis2 = Objective.objects.create(
        name="NIS2 compliance programme completed", category="compliance", type="compliance",
        owner=amelia, status="active", target_value="100", current_value="55", unit="%",
        measurement_frequency="quarterly", progress_percentage=55,
        target_date=days_ahead(111), **approved(elise),
    )
    obj_edr = Objective.objects.create(
        name="EDR deployed on all workstations", category="integrity", type="security",
        owner=marc, status="achieved", target_value="100", current_value="100", unit="%",
        measurement_frequency="monthly", progress_percentage=100,
        target_date=months_ago(3), **approved(elise),
    )
    for o in [obj_iso, obj_phishing, obj_mfa, obj_scada, obj_nis2, obj_edr]:
        o.scopes.set([scope_group])
    obj_nis2.related_issues.set([issue_nis2])
    obj_iso.related_stakeholders.set([sh_excom])

    swot_analysis_date = months_ago(4)
    swot = SwotAnalysis.objects.create(
        name=f"{swot_analysis_date.year} Security posture SWOT",
        description="Annual strategic review of the security programme ahead of the certification audit.",
        analysis_date=swot_analysis_date,
        review_date=swot_analysis_date + timedelta(days=365),
        validated_by=elise, validated_at=NOW, **approved(elise),
    )
    swot.scopes.set([scope_group])
    swot_items = [
        ("strength", "Dedicated 24x7 SOC with managed detection on IT and a maturing OT coverage", "high"),
        ("strength", "Strong OT engineering culture and documented operating procedures on plants", "medium"),
        ("weakness", "Legacy SCADA components close to end of support in two plants", "high"),
        ("weakness", "Single production datacenter without an active recovery site", "high"),
        ("opportunity", "NIS2 programme unlocks budget for OT segmentation and monitoring", "high"),
        ("opportunity", "Cloud migration simplifies patching and disaster recovery", "medium"),
        ("threat", "Ransomware groups actively targeting European energy operators", "high"),
        ("threat", "Supply chain compromise through industrial vendors' remote access", "high"),
    ]
    for order, (quadrant, desc, impact) in enumerate(swot_items, 1):
        SwotItem.objects.create(
            swot_analysis=swot, quadrant=quadrant, description=desc,
            impact_level=impact, order=order,
        )
    SwotStrategy.objects.create(
        swot_analysis=swot, quadrant="so", order=1,
        description="Use the SOC maturity and NIS2 budget to extend detection coverage to all OT segments.",
    )
    SwotStrategy.objects.create(
        swot_analysis=swot, quadrant="wt", order=2,
        description="Prioritise segmentation and immutable backups to contain ransomware impact on legacy SCADA.",
    )

    role_ciso = Role.objects.create(
        name="Chief Information Security Officer", type="governance", is_mandatory=True,
        source_standard="ISO/IEC 27001:2022 clause 5.3", **approved(elise),
    )
    role_ciso.assigned_users.set([elise])
    role_dpo = Role.objects.create(
        name="Data Protection Officer", type="governance", is_mandatory=True,
        source_standard="GDPR article 37", **approved(elise),
    )
    role_dpo.assigned_users.set([amelia])
    role_soc = Role.objects.create(
        name="SOC Manager", type="operational", is_mandatory=True,
        description="Leads detection and response operations; recruitment in progress.",
        **approved(elise),
    )
    role_irl = Role.objects.create(
        name="Incident Response Lead", type="operational", **approved(elise),
    )
    role_irl.assigned_users.set([marc])
    role_bcm = Role.objects.create(
        name="Business Continuity Manager", type="governance", is_mandatory=True,
        source_standard="ISO 22301", **approved(elise),
    )
    role_bcm.assigned_users.set([david])
    for r in [role_ciso, role_dpo, role_soc, role_irl, role_bcm]:
        r.scopes.set([scope_group])

    act_generation = Activity.objects.create(
        name="Electricity generation", type="core_business", criticality="critical",
        description="Operation of the wind, solar and hydro production fleet.",
        owner=thomas, status="active", **approved(elise),
    )
    act_trading = Activity.objects.create(
        name="Energy trading & forecasting", type="core_business", criticality="high",
        owner=david, status="active", **approved(elise),
    )
    act_billing = Activity.objects.create(
        name="Customer billing", type="support", criticality="high",
        owner=ines, status="active", **approved(elise),
    )
    act_maintenance = Activity.objects.create(
        name="Plant maintenance", type="core_business", criticality="high",
        owner=thomas, status="active", **approved(elise),
    )
    act_itsm = Activity.objects.create(
        name="IT service management", type="support", criticality="medium",
        owner=marc, status="active", **approved(elise),
    )
    act_reporting = Activity.objects.create(
        name="Regulatory reporting", type="management", criticality="medium",
        owner=amelia, status="active", **approved(elise),
    )
    for a in [act_generation, act_trading, act_billing, act_maintenance, act_itsm, act_reporting]:
        a.scopes.set([scope_group])
    act_generation.scopes.add(scope_ot)
    act_maintenance.scopes.add(scope_ot)
    act_billing.scopes.add(scope_cust)
    act_generation.related_objectives.set([obj_scada])
    act_reporting.related_stakeholders.set([sh_regulator, sh_anssi])

    Responsibility.objects.create(
        role=role_ciso, raci_type="accountable",
        description="Owns the ISMS, the risk register and the security budget.",
    )
    Responsibility.objects.create(
        role=role_dpo, raci_type="accountable",
        description="Maintains the records of processing and handles data subject requests.",
        related_activity=act_billing,
    )
    Responsibility.objects.create(
        role=role_irl, raci_type="responsible",
        description="Coordinates incident triage, containment and post-incident reviews.",
    )
    Responsibility.objects.create(
        role=role_bcm, raci_type="responsible",
        description="Maintains continuity plans for generation and dispatch activities.",
        related_activity=act_generation,
    )

    # ------------------------------------------------------------------ assets
    _phase("Suppliers and assets...")
    st_cloud = SupplierType.objects.create(
        name="Cloud & hosting provider", description="IaaS, PaaS and colocation suppliers.",
    )
    st_mssp = SupplierType.objects.create(
        name="Managed security services", description="SOC, detection and response providers.",
    )
    st_industrial = SupplierType.objects.create(
        name="Industrial equipment vendor", description="Turbine, PLC and SCADA vendors.",
    )
    st_saas = SupplierType.objects.create(
        name="SaaS vendor", description="Software-as-a-service business applications.",
    )
    st_facility = SupplierType.objects.create(
        name="Facility services", description="Maintenance, cleaning and physical services.",
    )
    str_iso_cert = SupplierTypeRequirement.objects.create(
        supplier_type=st_cloud, title="Valid ISO/IEC 27001 certification",
        description="Certificate covering the hosting scope, renewed annually.",
    )
    str_eu_data = SupplierTypeRequirement.objects.create(
        supplier_type=st_cloud, title="EU data residency",
        description="All customer data stored and processed within the EU.",
    )
    str_soc2 = SupplierTypeRequirement.objects.create(
        supplier_type=st_mssp, title="Independent assurance report (SOC 2 type II)",
    )
    str_patch_sla = SupplierTypeRequirement.objects.create(
        supplier_type=st_industrial, title="Security patch SLA on industrial firmware",
        description="Critical vulnerabilities patched or mitigated within 30 days.",
    )
    str_dpa = SupplierTypeRequirement.objects.create(
        supplier_type=st_saas, title="GDPR data processing agreement",
    )

    sup_cloudnord = Supplier.objects.create(
        name="CloudNord", type=st_cloud, criticality="critical",
        description="IaaS and colocation provider hosting production workloads.",
        contact_name="Account team", contact_email="account@cloudnord.example",
        country="France", contract_reference="CTR-2024-031",
        address="2 Rue Kellermann, 59100 Roubaix, France",
        latitude=50.6916, longitude=3.2014,
        contract_start_date=months_ago(28), contract_end_date=months_ahead(8),
        owner=marc, status="active", **approved(elise),
    )
    sup_sentinel = Supplier.objects.create(
        name="SentinelWatch", type=st_mssp, criticality="high",
        description="24x7 managed SOC operating the SIEM platform.",
        country="France", contract_reference="CTR-2023-104",
        address="92 Avenue des Champs-Elysees, 75008 Paris, France",
        latitude=48.8698, longitude=2.3079,
        contract_start_date=years_ago(3), contract_end_date=days_ahead(2),
        owner=elise, status="active", **approved(elise),
    )
    sup_turbintech = Supplier.objects.create(
        name="TurbinTech GmbH", type=st_industrial, criticality="high",
        description="Turbine vendor with permanent remote maintenance access.",
        country="Germany", contract_reference="CTR-2022-018",
        address="Dreekamp 5, 26605 Aurich, Germany",
        latitude=53.4719, longitude=7.4828,
        contract_start_date=years_ago(4.5), contract_end_date=years_ahead(2.5),
        owner=thomas, status="active", **approved(elise),
    )
    sup_paycore = Supplier.objects.create(
        name="PayCore", type=st_saas, criticality="high",
        description="Payment processing service for customer invoicing.",
        country="Netherlands", contract_reference="CTR-2024-077",
        address="Simon Carmiggeltstraat 6-50, 1011 DJ Amsterdam, Netherlands",
        latitude=52.3743, longitude=4.9009,
        contract_start_date=months_ago(22), contract_end_date=months_ahead(14),
        owner=ines, status="active", **approved(elise),
    )
    sup_hrline = Supplier.objects.create(
        name="HRline", type=st_saas, criticality="medium",
        description="HR information system (SaaS).",
        country="France", address="32 Rue de la Republique, 69002 Lyon, France",
        latitude=45.7640, longitude=4.8357,
        contract_start_date=years_ago(3.5),
        contract_end_date=months_ahead(6), owner=amelia, status="active", **approved(elise),
    )
    sup_facil = Supplier.objects.create(
        name="FacilEnergie Services", type=st_facility, criticality="low",
        description="Facility maintenance for the Lyon HQ; contract renewal under negotiation.",
        country="France", contract_reference="CTR-2021-090",
        address="47 Cours Emile Zola, 69100 Villeurbanne, France",
        latitude=45.7679, longitude=4.8795,
        contract_start_date=years_ago(5), contract_end_date=days_ago(59),
        owner=david, status="active", **approved(elise),
    )
    # Subsidiary (filiale): the arm of CloudNord that operates the physical
    # data centers, kept as its own supplier record under its parent company.
    sup_cloudnord_dc = Supplier.objects.create(
        name="CloudNord Data Centers", type=st_cloud, criticality="high",
        parent_company=sup_cloudnord,
        description="Wholly-owned subsidiary operating CloudNord's Roubaix data centers.",
        country="France", address="2 Rue Kellermann, 59100 Roubaix, France",
        latitude=50.6916, longitude=3.2014,
        owner=marc, status="active", **approved(elise),
    )
    all_suppliers = [
        sup_cloudnord, sup_cloudnord_dc, sup_sentinel, sup_turbintech,
        sup_paycore, sup_hrline, sup_facil,
    ]
    for s in all_suppliers:
        s.scopes.set([scope_group])
        s.tags.set([tag_thirdparty])

    # Sub-processing chain (sous-délégataires): supplier -> sub-processor links.
    SupplierSubprocessor.objects.create(
        supplier=sup_paycore, subprocessor=sup_cloudnord,
        purpose="Production hosting of the payment platform",
        criticality="high", status="active",
        start_date=months_ago(20), created_by=ines,
    )
    SupplierSubprocessor.objects.create(
        supplier=sup_cloudnord, subprocessor=sup_cloudnord_dc,
        purpose="Physical data-center operation and hands-on remediation",
        criticality="high", status="active",
        start_date=years_ago(3), created_by=marc,
    )
    SupplierSubprocessor.objects.create(
        supplier=sup_hrline, subprocessor=sup_paycore,
        purpose="Payroll payment execution",
        criticality="medium", status="active",
        start_date=months_ago(14), created_by=amelia,
    )

    # ── Contracts (Documents) ────────────────────────────────
    _phase("Contracts...")
    _demo_pdf = (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"
    )

    def _attach_pdf(contract, name):
        contract.file_content = _demo_pdf
        contract.file_name = name
        contract.content_type = "application/pdf"
        contract.save(update_fields=["file_content", "file_name", "content_type"])

    ctr_cloudnord = Contract.objects.create(
        label="CloudNord IaaS master services agreement", status="under_review",
        start_date=months_ago(28), end_date=months_ahead(8),
        amount=480000, currency="EUR",
        notes="Production hosting and colocation. Under periodic renewal review.",
        **approved(elise),
    )
    ctr_cloudnord.scopes.set([scope_group])
    ctr_cloudnord.suppliers.set([sup_cloudnord])
    ctr_cloudnord.clients.set([sh_customers])
    ctr_cloudnord.tags.set([tag_thirdparty])
    _attach_pdf(ctr_cloudnord, "cloudnord-msa-2024.pdf")

    ctr_cloudnord_amendment = Contract.objects.create(
        label="Amendment 1 - additional region (Gravelines)", status="active",
        start_date=months_ago(6), end_date=months_ahead(8),
        amount=60000, currency="EUR", parent=ctr_cloudnord,
        notes="Adds a second availability region for disaster recovery.",
        **approved(elise),
    )
    ctr_cloudnord_amendment.scopes.set([scope_group])
    ctr_cloudnord_amendment.suppliers.set([sup_cloudnord])
    _attach_pdf(ctr_cloudnord_amendment, "cloudnord-amendment-1.pdf")

    ctr_sentinel = Contract.objects.create(
        label="SentinelWatch managed SOC agreement", status="active",
        start_date=years_ago(3), end_date=days_ahead(2),
        amount=240000, currency="EUR",
        notes="24x7 SOC. Expiring soon, renewal in progress.",
        **approved(elise),
    )
    ctr_sentinel.scopes.set([scope_group])
    ctr_sentinel.suppliers.set([sup_sentinel])
    ctr_sentinel.tags.set([tag_thirdparty])

    ctr_sentinel_renewal = Contract.objects.create(
        label="SentinelWatch managed SOC agreement (2026 renewal)", status="active",
        start_date=days_ahead(2), end_date=years_ahead(3),
        amount=255000, currency="EUR", supersedes=ctr_sentinel,
        notes="Renewal that cancels and replaces the 2023 SOC agreement.",
        **approved(elise),
    )
    ctr_sentinel_renewal.scopes.set([scope_group])
    ctr_sentinel_renewal.suppliers.set([sup_sentinel])
    ctr_sentinel_renewal.tags.set([tag_thirdparty])

    ctr_facil = Contract.objects.create(
        label="FacilEnergie facility maintenance (archived)", status="archived",
        start_date=years_ago(5), end_date=days_ago(59),
        amount=85000, currency="EUR",
        notes="Not renewed; replaced by an internal facilities team.",
        **approved(elise),
    )
    ctr_facil.scopes.set([scope_group])
    ctr_facil.suppliers.set([sup_facil])

    ctr_paycore = Contract.objects.create(
        label="PayCore payment processing agreement", status="signing",
        start_date=days_ahead(20), amount=120000, currency="EUR",
        notes="New payment processing contract, awaiting signature by both parties.",
        **approved(elise),
    )
    ctr_paycore.scopes.set([scope_group])
    ctr_paycore.suppliers.set([sup_paycore])
    ctr_paycore.tags.set([tag_thirdparty])

    sr_cloud_iso_due = months_ahead(11)
    sr_cloud_iso = SupplierRequirement.objects.create(
        supplier=sup_cloudnord, source_type_requirement=str_iso_cert,
        title="Valid ISO/IEC 27001 certification", compliance_status="compliant",
        evidence=f"Certificate FR-27001-2210, valid until {sr_cloud_iso_due:%Y-%m}.",
        due_date=sr_cloud_iso_due, verified_at=NOW, verified_by=ines,
    )
    SupplierRequirement.objects.create(
        supplier=sup_cloudnord, source_type_requirement=str_eu_data,
        title="EU data residency", compliance_status="compliant",
        evidence="Contractual annex D; all regions located in France.",
        verified_at=NOW, verified_by=ines,
    )
    sr_sentinel_soc2 = SupplierRequirement.objects.create(
        supplier=sup_sentinel, source_type_requirement=str_soc2,
        title="Independent assurance report (SOC 2 type II)",
        compliance_status="partially_compliant",
        evidence="Latest assurance report received; scope excludes the OT monitoring service.",
    )
    SupplierRequirement.objects.create(
        supplier=sup_turbintech, source_type_requirement=str_patch_sla,
        title="Security patch SLA on industrial firmware",
        compliance_status="non_compliant",
        evidence="Current contract has no security patching commitment.",
        due_date=days_ahead(94),
    )
    SupplierRequirement.objects.create(
        supplier=sup_paycore, source_type_requirement=str_dpa,
        title="GDPR data processing agreement", compliance_status="compliant",
        verified_at=NOW, verified_by=amelia,
    )
    SupplierRequirement.objects.create(
        supplier=sup_hrline, source_type_requirement=str_dpa,
        title="GDPR data processing agreement", compliance_status="not_assessed",
    )
    SupplierRequirementReview.objects.create(
        supplier_requirement=sr_cloud_iso, review_date=days_ago(169),
        reviewer=ines, result="compliant",
        comment="Certificate verified against the accreditation registry.",
    )
    SupplierRequirementReview.objects.create(
        supplier_requirement=sr_sentinel_soc2, review_date=days_ago(115),
        reviewer=ines, result="partially_compliant",
        comment="OT monitoring still out of the assurance scope; uplift requested.",
    )
    SupplierRequirementReview.objects.create(
        supplier_requirement=sr_sentinel_soc2, review_date=days_ago(4),
        reviewer=ines, result="not_assessed",
        comment="Scheduled review of the latest report covering the OT extension.",
    )

    ea_control = EssentialAsset.objects.create(
        name="Energy production control", type="business_process", category="core_process",
        description="Real-time supervision and control of the production fleet.",
        owner=thomas, custodian=marc,
        confidentiality_level=2, integrity_level=4, availability_level=4,
        availability_justification="Loss of supervision forces production curtailment within minutes.",
        max_tolerable_downtime="15 minutes", recovery_time_objective="30 minutes",
        recovery_point_objective="5 minutes", data_classification="restricted",
        status="active", **approved(elise),
    )
    ea_billing = EssentialAsset.objects.create(
        name="Customer billing & invoicing", type="business_process", category="core_process",
        owner=ines, confidentiality_level=3, integrity_level=4, availability_level=3,
        data_classification="confidential", status="active", **approved(elise),
    )
    ea_custdata = EssentialAsset.objects.create(
        name="Customer personal data", type="information", category="personal_data",
        description="Identity, contact and consumption data of 240k customers.",
        owner=amelia, confidentiality_level=4, integrity_level=3, availability_level=2,
        data_classification="confidential", personal_data=True,
        personal_data_categories=["identity", "contact", "billing", "consumption"],
        regulatory_constraints="GDPR; energy sector data retention rules.",
        status="active", **approved(elise),
    )
    ea_forecast = EssentialAsset.objects.create(
        name="Production forecasting models", type="information", category="strategic_data",
        owner=david, confidentiality_level=3, integrity_level=3, availability_level=2,
        data_classification="confidential", status="active", **approved(elise),
    )
    ea_telemetry = EssentialAsset.objects.create(
        name="SCADA telemetry & historian data", type="information", category="operational_data",
        owner=thomas, confidentiality_level=2, integrity_level=4, availability_level=4,
        data_classification="internal", status="active", **approved(elise),
    )
    ea_hr = EssentialAsset.objects.create(
        name="Employee HR data", type="information", category="personal_data",
        owner=amelia, confidentiality_level=4, integrity_level=3, availability_level=2,
        personal_data=True, personal_data_categories=["identity", "payroll", "health"],
        data_classification="restricted", status="active", **approved(elise),
    )
    ea_trading = EssentialAsset.objects.create(
        name="Energy trading positions", type="information", category="financial_data",
        owner=david, confidentiality_level=4, integrity_level=4, availability_level=3,
        data_classification="restricted", status="active", **approved(elise),
    )
    essential_assets = [ea_control, ea_billing, ea_custdata, ea_forecast, ea_telemetry, ea_hr, ea_trading]
    for ea in essential_assets:
        ea.scopes.set([scope_group])
    # Just identified : its security needs are not assessed yet (the three
    # levels are empty, not "medium"), so it cannot become active and its page
    # lists what remains to be done. Kept out of ``essential_assets`` : nothing
    # depends on it yet.
    ea_contracts = EssentialAsset.objects.create(
        name="Supplier contracts repository", type="information", category="legal_data",
        description="Signed contracts, amendments and security annexes of every supplier.",
        owner=marc, created_by=marc,
    )
    ea_contracts.scopes.set([scope_group])
    ea_control.scopes.add(scope_ot)
    ea_telemetry.scopes.add(scope_ot)
    ea_billing.scopes.add(scope_cust)
    ea_custdata.scopes.add(scope_cust)
    ea_control.related_activities.set([act_generation])
    ea_telemetry.related_activities.set([act_generation, act_maintenance])
    ea_billing.related_activities.set([act_billing])
    ea_trading.related_activities.set([act_trading])
    ea_custdata.tags.set([tag_gdpr])
    ea_hr.tags.set([tag_gdpr])
    ea_control.tags.set([tag_scada, tag_critical])

    sa_scada = SupportAsset.objects.create(
        name="SCADA supervision servers", type="hardware", category="server",
        description="Redundant pair of supervision servers in the wind farm control room.",
        owner=thomas, location="Normandy Wind Farm", environment="production",
        exposure_level="internal", operating_system="Windows Server 2019",
        acquisition_date=years_ago(5), end_of_life_date=years_ahead(3),
        status="active", **approved(elise),
    )
    sa_historian = SupportAsset.objects.create(
        name="Plant historian database", type="software", category="database",
        description="Single-instance process historian aggregating telemetry from all plants.",
        owner=thomas, environment="production", exposure_level="internal",
        software_version="9.2", status="active", **approved(elise),
    )
    sa_portal = SupportAsset.objects.create(
        name="Customer portal", type="software", category="application",
        description="Self-service portal for contracts, invoices and consumption data.",
        owner=ines, environment="production", exposure_level="internet_facing",
        supplier=sup_cloudnord, status="active", **approved(elise),
    )
    sa_erp = SupportAsset.objects.create(
        name="ERP & billing platform", type="software", category="application",
        owner=marc, environment="production", exposure_level="internal",
        software_version="2024.2", status="active", **approved(elise),
    )
    sa_ad = SupportAsset.objects.create(
        name="Active Directory", type="software", category="middleware",
        owner=marc, environment="production", exposure_level="internal",
        status="active", **approved(elise),
    )
    sa_vpn = SupportAsset.objects.create(
        name="Perimeter VPN gateway", type="hardware", category="network_equipment",
        description="Remote access gateway for employees and third-party maintainers.",
        owner=marc, environment="production", exposure_level="internet_facing",
        manufacturer="NetSecure", model_name="NS-4400", software_version="10.2.1",
        status="active", **approved(elise),
    )
    sa_plc = SupportAsset.objects.create(
        name="Wind turbine PLCs", type="hardware", category="iot_device",
        description="Programmable controllers embedded in the 48 turbines.",
        owner=thomas, location="Normandy Wind Farm", environment="production",
        exposure_level="internal", manufacturer="TurbinTech", status="active", **approved(elise),
    )
    sa_laptops = SupportAsset.objects.create(
        name="Corporate laptop fleet", type="hardware", category="laptop",
        description="Around 800 managed laptops with EDR and disk encryption.",
        owner=marc, status="active", **approved(elise),
    )
    sa_backup = SupportAsset.objects.create(
        name="Immutable backup vault", type="hardware", category="storage",
        owner=marc, location="Roubaix Datacenter", environment="production",
        status="active", **approved(elise),
    )
    sa_collab = SupportAsset.objects.create(
        name="Collaboration suite", type="software", category="saas_application",
        owner=marc, exposure_level="internet_facing", status="active", **approved(elise),
    )
    sa_metering = SupportAsset.objects.create(
        name="Legacy metering gateway", type="hardware", category="network_equipment",
        description="End-of-life gateway collecting meter data at the hydro station; replacement planned.",
        owner=thomas, location="Alpine Hydro Station", environment="production",
        end_of_life_date=months_ago(3), status="active", **approved(elise),
    )
    sa_wan = SupportAsset.objects.create(
        name="MPLS WAN", type="network", category="wan",
        owner=marc, environment="production", status="active", **approved(elise),
    )
    sa_siem = SupportAsset.objects.create(
        name="SOC SIEM platform", type="software", category="security_tool",
        owner=elise, environment="production", supplier=sup_sentinel,
        status="active", **approved(elise),
    )
    support_assets = [sa_scada, sa_historian, sa_portal, sa_erp, sa_ad, sa_vpn, sa_plc,
                      sa_laptops, sa_backup, sa_collab, sa_metering, sa_wan, sa_siem]
    for sa in support_assets:
        sa.scopes.set([scope_group])
    for sa in [sa_scada, sa_historian, sa_plc, sa_metering]:
        sa.scopes.add(scope_ot)
        sa.tags.add(tag_scada)
    sa_portal.scopes.add(scope_cust)
    sa_portal.tags.add(tag_cloud)
    sa_collab.tags.add(tag_cloud)

    deps = [
        (ea_control, sa_scada, "runs_on", "critical", "partial", False,
         "Supervision runs on the redundant SCADA pair."),
        (ea_control, sa_plc, "managed_by", "critical", "none", True,
         "Turbine control depends on vendor PLCs with no fallback."),
        (ea_control, sa_historian, "stored_in", "high", "none", True,
         "Setpoint history needed for safe restart procedures."),
        (ea_telemetry, sa_historian, "stored_in", "critical", "none", True,
         "Single-instance historian, no replica."),
        (ea_telemetry, sa_scada, "transmitted_by", "high", "partial", False, ""),
        (ea_billing, sa_erp, "runs_on", "high", "partial", False, ""),
        (ea_billing, sa_wan, "transmitted_by", "medium", "full", False, ""),
        (ea_billing, sa_backup, "protected_by", "medium", "full", False, ""),
        (ea_custdata, sa_erp, "stored_in", "high", "partial", False, ""),
        (ea_custdata, sa_portal, "transmitted_by", "high", "partial", False, ""),
        (ea_forecast, sa_historian, "stored_in", "medium", "none", False,
         "Forecast models consume historian feeds."),
        (ea_trading, sa_erp, "stored_in", "critical", "partial", False, ""),
        (ea_hr, sa_collab, "stored_in", "medium", "partial", False, ""),
    ]
    for ea, sa, dtype, crit, redundancy, spof, desc in deps:
        AssetDependency.objects.create(
            essential_asset=ea, support_asset=sa, dependency_type=dtype,
            criticality=crit, redundancy_level=redundancy,
            is_single_point_of_failure=spof, description=desc,
            created_by=julien,
        )

    for sa, sup, dtype, crit, redundancy, spof in [
        (sa_portal, sup_cloudnord, "hosts", "critical", "none", True),
        (sa_erp, sup_cloudnord, "hosts", "high", "partial", False),
        (sa_siem, sup_sentinel, "manages", "high", "none", True),
        (sa_plc, sup_turbintech, "maintains", "high", "partial", False),
        (sa_portal, sup_paycore, "provides", "high", "partial", False),
    ]:
        SupplierDependency.objects.create(
            support_asset=sa, supplier=sup, dependency_type=dtype,
            criticality=crit, redundancy_level=redundancy,
            is_single_point_of_failure=spof,
            created_by=julien,
        )

    for sa, site, dtype, crit, redundancy in [
        (sa_scada, site_wind, "hosted_at", "critical", "none"),
        (sa_historian, site_dc, "hosted_at", "high", "none"),
        (sa_erp, site_dc, "hosted_at", "high", "partial"),
        (sa_vpn, site_hq, "located_at", "high", "none"),
        (sa_metering, site_hydro, "located_at", "medium", "none"),
    ]:
        SiteAssetDependency.objects.create(
            support_asset=sa, site=site, dependency_type=dtype,
            criticality=crit, redundancy_level=redundancy,
            created_by=julien,
        )

    for site, sup, dtype, crit in [
        (site_dc, sup_cloudnord, "hosts", "critical"),
        (site_wind, sup_turbintech, "maintains", "high"),
        (site_hq, sup_facil, "maintains", "medium"),
    ]:
        SiteSupplierDependency.objects.create(
            site=site, supplier=sup, dependency_type=dtype, criticality=crit,
            created_by=julien,
        )

    grp_ot = AssetGroup.objects.create(
        name="OT infrastructure", type="hardware", owner=thomas, status="active",
        description="Industrial control assets across the production plants.",
        **approved(elise),
    )
    grp_ot.members.set([sa_scada, sa_plc, sa_metering])
    grp_cloud = AssetGroup.objects.create(
        name="Cloud & SaaS services", type="software", owner=marc, status="active",
        **approved(elise),
    )
    grp_cloud.members.set([sa_portal, sa_collab, sa_siem])
    grp_euc = AssetGroup.objects.create(
        name="End-user computing", type="hardware", owner=marc, status="active",
        **approved(elise),
    )
    grp_euc.members.set([sa_laptops])
    for g in [grp_ot, grp_cloud, grp_euc]:
        g.scopes.set([scope_group])

    val_custdata_old = years_ago(1)
    val_custdata_new = months_ago(5)
    AssetValuation.objects.create(
        essential_asset=ea_custdata, evaluation_date=val_custdata_old,
        confidentiality_level=3, integrity_level=3, availability_level=2,
        evaluated_by=amelia, context=f"{val_custdata_old.year} annual review",
        justification="Initial valuation at confidential level.",
    )
    AssetValuation.objects.create(
        essential_asset=ea_custdata, evaluation_date=val_custdata_new,
        confidentiality_level=4, integrity_level=3, availability_level=2,
        evaluated_by=amelia, context=f"{val_custdata_new.year} annual review",
        justification="Raised confidentiality after the portal exposure assessment.",
    )
    AssetValuation.objects.create(
        essential_asset=ea_telemetry, evaluation_date=days_ago(136),
        confidentiality_level=2, integrity_level=4, availability_level=4,
        evaluated_by=thomas, context="EBIOS RM workshop 1",
        justification="Integrity and availability drive safe plant operation.",
    )

    # -------------------------------------------------------------- compliance
    _phase("Frameworks and requirements...")

    def build_framework(meta, sections_table, category_per_section=None, default_priority="medium"):
        fw = Framework.objects.create(**meta)
        fw.scopes.set([scope_group])
        reqs = {}
        for s_idx, (sec_ref, sec_name, items) in enumerate(sections_table, 1):
            section = Section.objects.create(
                framework=fw, reference=sec_ref, name=sec_name, order=s_idx,
            )
            for r_idx, (num, title) in enumerate(items, 1):
                category = (category_per_section or {}).get(sec_ref, "organizational")
                reqs[num] = Requirement.objects.create(
                    framework=fw, section=section, requirement_number=num,
                    name=title,
                    description=f"{title}. Implemented and maintained as part of the Voltara ISMS.",
                    type="mandatory", category=category, priority=default_priority,
                    owner=elise, **approved(elise),
                )
        return fw, reqs

    fw_iso, iso_reqs = build_framework(
        dict(
            name="ISO/IEC 27001:2022", short_name="ISO 27001",
            description="Information security management systems: requirements (Annex A controls).",
            type="standard", category="information_security", framework_version="2022",
            issuing_body="ISO/IEC", is_mandatory=True, owner=elise, status="active",
            effective_date=months_ago(18), review_date=days_ago(39),
            **approved(elise),
        ),
        TBL["ISO27001_SECTIONS"],
        category_per_section={"A.5": "organizational", "A.6": "human", "A.7": "physical", "A.8": "technical"},
    )
    fw_nis2, nis2_reqs = build_framework(
        dict(
            name="NIS2 Directive (EU) 2022/2555", short_name="NIS2",
            description="Measures for a high common level of cybersecurity across the Union.",
            type="regulation", category="sector_specific", jurisdiction="European Union",
            issuing_body="European Union", is_mandatory=True, owner=amelia, status="active",
            effective_date=months_ago(20), **approved(elise),
        ),
        TBL["NIS2_SECTIONS"],
        category_per_section={"Art. 20": "organizational", "Art. 21": "organizational", "Art. 23": "organizational"},
        default_priority="high",
    )
    fw_gdpr, gdpr_reqs = build_framework(
        dict(
            name="General Data Protection Regulation", short_name="GDPR",
            description="Regulation (EU) 2016/679 on the protection of personal data.",
            type="law", category="privacy", jurisdiction="European Union",
            issuing_body="European Union", is_mandatory=True, owner=amelia, status="active",
            effective_date=years_ago(8), **approved(elise),
        ),
        TBL["GDPR_SECTIONS"],
        category_per_section={"Ch. II": "legal", "Ch. III": "legal", "Ch. IV": "organizational"},
    )
    fw_vsb, vsb_reqs = build_framework(
        dict(
            name="Voltara Security Baseline", short_name="VSB",
            description="Internal minimum security requirements applicable to all systems.",
            type="internal_policy", category="internal", framework_version="3.1",
            issuing_body="Voltara Energy", owner=elise, status="active",
            effective_date=months_ago(10), **approved(elise),
        ),
        TBL["BASELINE_SECTIONS"],
        category_per_section={"VSB-1": "technical", "VSB-2": "technical", "VSB-3": "organizational"},
    )
    fw_nis2.tags.set([tag_nis2])
    fw_gdpr.tags.set([tag_gdpr])

    # ── Certificates (Documents) ─────────────────────────────
    # The company's own certificates, each attached to the framework
    # (référentiel) it attests compliance to. Two extra certification
    # référentiels (HDS, ISO 9001) round out the demo set.
    _phase("Certificates...")

    fw_hds = Framework.objects.create(
        name="Hébergement de Données de Santé (HDS)", short_name="HDS",
        description="French health-data hosting certification referential.",
        type="standard", category="sector_specific", framework_version="2018",
        issuing_body="ANS", jurisdiction="France", owner=elise, status="active",
        **approved(elise),
    )
    fw_hds.scopes.set([scope_group])
    fw_iso9001 = Framework.objects.create(
        name="ISO 9001:2015", short_name="ISO 9001",
        description="Quality management systems: requirements.",
        type="standard", category="quality", framework_version="2015",
        issuing_body="ISO", owner=elise, status="active",
        **approved(elise),
    )
    fw_iso9001.scopes.set([scope_group])

    # ISO/IEC 27001 : current 2022 certificate, renewing the lapsed 2013 one.
    cert_iso27001_2013 = Certificate.objects.create(
        label="ISO/IEC 27001:2013 certificate", framework=fw_iso, status="expired",
        issuer="AFNOR Certification", certificate_number="FR-27001-1909",
        issue_date=years_ago(6), expiry_date=years_ago(0.5),
        scope_statement="ISMS covering the energy management platform hosting and operations.",
        notes="Superseded by the 2022 transition certificate.",
        **approved(elise),
    )
    cert_iso27001_2013.scopes.set([scope_group])
    cert_iso27001_2013.sites.set([site_dc])

    cert_iso27001 = Certificate.objects.create(
        label="ISO/IEC 27001:2022 certificate", framework=fw_iso, status="certified",
        issuer="AFNOR Certification", certificate_number="FR-27001-2210",
        issue_date=months_ago(5), expiry_date=years_ahead(2.5),
        scope_statement=(
            "Information security management system for the SCADA supervision "
            "platform, the customer self-service portal and the supporting IT "
            "infrastructure, operated from the Paris datacenter and Lyon HQ."
        ),
        supersedes=cert_iso27001_2013,
        notes="Renews and replaces the 2013 certificate after the 2022 transition audit.",
        **approved(elise),
    )
    cert_iso27001.scopes.set([scope_group, scope_it])
    cert_iso27001.sites.set([site_dc, site_hq])
    cert_iso27001.tags.set([tag_nis2])
    _attach_pdf(cert_iso27001, "iso27001-2022-voltara.pdf")

    # HDS : health-data hosting certificate, currently in its renewal audit.
    cert_hds = Certificate.objects.create(
        label="HDS certificate (health data hosting)", framework=fw_hds,
        status="under_renewal", issuer="Bureau Veritas Certification",
        certificate_number="HDS-2023-0481",
        issue_date=years_ago(3), expiry_date=months_ahead(1),
        scope_statement="Hosting of health-related telemetry for energy-assisted care sites.",
        notes="Surveillance / renewal audit scheduled before expiry.",
        **approved(elise),
    )
    cert_hds.scopes.set([scope_group, scope_it])
    cert_hds.sites.set([site_dc])
    _attach_pdf(cert_hds, "hds-2023-voltara.pdf")

    # ISO 9001 : quality management, certified.
    cert_iso9001 = Certificate.objects.create(
        label="ISO 9001:2015 certificate", framework=fw_iso9001,
        status="certified", issuer="LRQA", certificate_number="QMS-9001-7782",
        issue_date=years_ago(2), expiry_date=years_ahead(1),
        scope_statement="Quality management for energy delivery and customer operations.",
        **approved(elise),
    )
    cert_iso9001.scopes.set([scope_group])
    cert_iso9001.sites.set([site_hq])

    # NIS2 : initial certification audit under way (assessment stage).
    cert_nis2 = Certificate.objects.create(
        label="NIS2 conformity assessment", framework=fw_nis2,
        status="assessment", issuer="ANSSI",
        issue_date=months_ago(1),
        scope_statement="Initial conformity assessment of the SCADA supervision platform.",
        notes="Certification audit in progress; no certificate issued yet.",
        **approved(elise),
    )
    cert_nis2.scopes.set([scope_group, scope_it])
    cert_nis2.sites.set([site_dc])

    for num in ["A.8.4", "A.8.28", "A.8.30"]:
        r = iso_reqs[num]
        r.is_applicable = False
        r.applicability_justification = "No in-house software development within the certification scope."
        r.save()
    for num in ["A.5.15", "A.5.24", "A.8.7", "A.8.13", "A.8.22", "A.5.19"]:
        r = iso_reqs[num]
        r.priority = "high"
        r.save()

    mappings = [
        (iso_reqs["A.5.24"], nis2_reqs["NIS2-21.b"], "equivalent", "full",
         "Both require an incident management capability with defined responsibilities."),
        (iso_reqs["A.5.30"], nis2_reqs["NIS2-21.c"], "partial_overlap", "partial",
         "ICT readiness for business continuity partially covers the NIS2 continuity measure."),
        (iso_reqs["A.5.19"], nis2_reqs["NIS2-21.d"], "partial_overlap", "partial",
         "Supplier relationship security underpins the NIS2 supply chain measure."),
        (iso_reqs["A.8.5"], nis2_reqs["NIS2-21.j"], "equivalent", "full",
         "Secure authentication maps to the NIS2 multi-factor authentication measure."),
        (iso_reqs["A.6.3"], nis2_reqs["NIS2-21.g"], "equivalent", "full",
         "Awareness and training requirements are aligned."),
        (iso_reqs["A.8.24"], nis2_reqs["NIS2-21.h"], "equivalent", "full",
         "Cryptography policies cover the NIS2 encryption measure."),
        (iso_reqs["A.5.34"], gdpr_reqs["GDPR-32"], "related", "partial",
         "PII protection control supports the GDPR security of processing obligation."),
        (iso_reqs["A.8.13"], vsb_reqs["VSB-2.1"], "includes", "full",
         "The internal backup rule operationalises the Annex A backup control."),
    ]
    for src, tgt, mtype, coverage, justification in mappings:
        RequirementMapping.objects.create(
            source_requirement=src, target_requirement=tgt, mapping_type=mtype,
            coverage_level=coverage, justification=justification, created_by=ines,
        )

    _phase("Assessments and results...")
    ISO_RESULT_OVERRIDES = {
        "major_non_conformity": ["A.5.26", "A.8.22"],
        "minor_non_conformity": ["A.5.18", "A.5.20", "A.5.21", "A.6.5", "A.7.4", "A.8.8", "A.8.12", "A.8.19"],
        "observation": ["A.8.17", "A.5.13", "A.7.7", "A.8.33", "A.5.28", "A.6.7"],
        "improvement_opportunity": ["A.8.15", "A.5.7", "A.8.16", "A.5.23"],
        "strength": ["A.6.3", "A.8.13", "A.5.24"],
        "not_assessed": ["A.5.32", "A.5.33", "A.5.35", "A.5.36", "A.7.13", "A.7.14", "A.8.34"],
    }
    FINDING_TEXT = {
        "A.5.26": "Incident response procedures exist for IT but have never been exercised on the OT environment.",
        "A.8.22": "The office IT network and the industrial control segments are not strictly segregated.",
        "A.5.18": "Quarterly access reviews are performed but the evidence is not retained.",
        "A.5.20": "Two supplier contracts lack the standard security clauses.",
    }

    def apply_results(assessment, requirements_by_num, overrides):
        status_by_num = {}
        for status_value, nums in overrides.items():
            for num in nums:
                status_by_num[num] = status_value
        for res in assessment.results.select_related("requirement"):
            num = res.requirement.requirement_number
            if res.compliance_status == "not_applicable":
                continue
            status_value = status_by_num.get(num, "compliant")
            res.compliance_status = status_value
            res.compliance_level = COMPLIANCE_LEVEL_DEFAULTS[status_value]
            if num in FINDING_TEXT:
                res.finding = FINDING_TEXT[num]
            if status_value == "compliant":
                res.evidence = "Reviewed during the audit interviews and document sampling."
            res.save()
        assessment.recalculate_counts()

    # Every audit is completed and dated in the past, spread across the last
    # ~8 months, so the assessment register always reads as a mature programme
    # with no half-finished or not-yet-started audits on a fresh seed.
    asm_iso_start, asm_iso_end = days_ago(55), days_ago(35)
    asm_iso = ComplianceAssessment.objects.create(
        name=f"ISO 27001 internal audit {asm_iso_end.year}",
        description="Annual internal audit covering the full Annex A control set before the certification audit.",
        assessor=sofia, created_by=sofia,
        assessment_start_date=asm_iso_start, assessment_end_date=asm_iso_end,
        status="completed",
    )
    asm_iso.scopes.set([scope_group])
    asm_iso.frameworks.set([fw_iso])
    asm_iso.sync_results(sofia)
    apply_results(asm_iso, iso_reqs, ISO_RESULT_OVERRIDES)

    asm_gdpr_start, asm_gdpr_end = days_ago(165), days_ago(147)
    asm_gdpr = ComplianceAssessment.objects.create(
        name=f"GDPR compliance review {asm_gdpr_end.year}",
        assessor=amelia, created_by=amelia,
        assessment_start_date=asm_gdpr_start, assessment_end_date=asm_gdpr_end,
        status="completed",
    )
    asm_gdpr.scopes.set([scope_group])
    asm_gdpr.frameworks.set([fw_gdpr])
    asm_gdpr.sync_results(amelia)
    apply_results(asm_gdpr, gdpr_reqs, {
        "minor_non_conformity": ["GDPR-30", "GDPR-35"],
        "observation": ["GDPR-13"],
        "improvement_opportunity": ["GDPR-28"],
    })

    asm_nis2_start, asm_nis2_end = days_ago(225), days_ago(207)
    asm_nis2 = ComplianceAssessment.objects.create(
        name="NIS2 gap assessment",
        assessor=ines, created_by=ines,
        assessment_start_date=asm_nis2_start, assessment_end_date=asm_nis2_end,
        status="completed",
    )
    asm_nis2.scopes.set([scope_group])
    asm_nis2.frameworks.set([fw_nis2])
    asm_nis2.sync_results(ines)
    apply_results(asm_nis2, nis2_reqs, {
        "major_non_conformity": ["NIS2-23.1"],
        "minor_non_conformity": ["NIS2-21.d", "NIS2-21.j", "NIS2-23.2"],
        "improvement_opportunity": ["NIS2-21.f", "NIS2-21.g"],
        "not_assessed": ["NIS2-20.2", "NIS2-23.3"],
    })

    asm_vsb_start, asm_vsb_end = days_ago(100), days_ago(86)
    asm_vsb = ComplianceAssessment.objects.create(
        name=f"Security baseline self-check {semester_label(asm_vsb_end)}",
        assessor=ines, created_by=ines,
        assessment_start_date=asm_vsb_start, assessment_end_date=asm_vsb_end,
        status="completed",
    )
    asm_vsb.scopes.set([scope_group])
    asm_vsb.frameworks.set([fw_vsb])
    asm_vsb.sync_results(ines)
    apply_results(asm_vsb, vsb_reqs, {
        "major_non_conformity": ["VSB-2.3"],
        "minor_non_conformity": ["VSB-1.2", "VSB-3.3"],
    })

    asm_stage1_start, asm_stage1_end = days_ago(20), days_ago(16)
    asm_stage1 = ComplianceAssessment.objects.create(
        name="ISO 27001 certification audit : stage 1",
        description="Stage 1 documentation review by the certification body.",
        assessor=sofia, created_by=elise,
        assessment_start_date=asm_stage1_start, assessment_end_date=asm_stage1_end,
        status="completed",
    )
    asm_stage1.scopes.set([scope_group])
    asm_stage1.frameworks.set([fw_iso])
    asm_stage1.sync_results(sofia)
    apply_results(asm_stage1, iso_reqs, {
        "observation": ["A.5.1", "A.5.37"],
        "improvement_opportunity": ["A.8.9"],
    })

    # Several audits are deliberately left in progress, on different date ranges
    # and assigned to different assessors, so the demo exercises that state and
    # the "my assessments" / calendar views look realistic. Each one has only a
    # fraction of its controls reviewed so far (mostly compliant with a few
    # findings), the rest still pending. Relative dates keep them always ongoing.
    def seed_in_progress_audit(name, description, framework, assessor, start, end,
                               fraction, findings):
        asm = ComplianceAssessment.objects.create(
            name=name, description=description, assessor=assessor, created_by=assessor,
            assessment_start_date=start, assessment_end_date=end, status="in_progress",
        )
        asm.scopes.set([scope_group])
        asm.frameworks.set([framework])
        asm.sync_results(assessor)
        results = list(
            asm.results.select_related("requirement").order_by("requirement__requirement_number")
        )
        for idx, res in enumerate(results[: int(len(results) * fraction)]):
            if res.compliance_status == "not_applicable":
                continue
            status_value = findings.get(idx, "compliant")
            res.compliance_status = status_value
            res.compliance_level = COMPLIANCE_LEVEL_DEFAULTS[status_value]
            if status_value == "compliant":
                res.evidence = "Reviewed during the audit interviews and sampling."
            res.save()
        asm.recalculate_counts()
        return asm

    seed_in_progress_audit(
        "ISO 27001 certification audit : stage 2",
        "Stage 2 certification audit by the certification body, currently under way.",
        fw_iso, sofia, days_ago(5), days_ahead(9), 0.45,
        {3: "minor_non_conformity", 7: "observation",
         12: "minor_non_conformity", 18: "improvement_opportunity"},
    )
    seed_in_progress_audit(
        "NIS2 annual re-assessment",
        "Annual review of the NIS2 measures, in progress.",
        fw_nis2, ines, days_ago(12), days_ahead(16), 0.6,
        {1: "minor_non_conformity", 4: "improvement_opportunity"},
    )
    seed_in_progress_audit(
        "GDPR processing activities review",
        "Periodic review of the records of processing and security of processing, in progress.",
        fw_gdpr, amelia, days_ago(22), days_ahead(3), 0.35,
        {0: "observation", 3: "minor_non_conformity"},
    )

    # An assessment as its creation dialog leaves it : what it measures
    # against and who leads it. Its page asks for its dates, which its
    # lifecycle waits for before the assessment is planned.
    asm_surveillance = ComplianceAssessment.objects.create(
        name=f"ISO 27001 surveillance audit {(TODAY.year + 1)}",
        assessor=sofia, created_by=elise, status="draft",
    )
    asm_surveillance.scopes.set([scope_group])
    asm_surveillance.frameworks.set([fw_iso])
    asm_surveillance.sync_results(sofia)

    f_major = Finding.objects.create(
        assessment=asm_iso, finding_type="major_nc", assessor=sofia, created_by=sofia,
        description=FINDING_TEXT["A.5.26"],
        recommendation="Plan and run at least one OT incident response exercise per year.",
        evidence="Interviews with the OT team; exercise log empty for the plants.",
        workflow_state="validated",
    )
    f_major.requirements.set([iso_reqs["A.5.26"], iso_reqs["A.5.29"]])
    f_minor1 = Finding.objects.create(
        assessment=asm_iso, finding_type="minor_nc", assessor=sofia, created_by=sofia,
        description=FINDING_TEXT["A.5.18"],
        recommendation="Retain signed review records for at least three years.",
        workflow_state="validated",
    )
    f_minor1.requirements.set([iso_reqs["A.5.18"]])
    f_minor2 = Finding.objects.create(
        assessment=asm_iso, finding_type="minor_nc", assessor=sofia, created_by=sofia,
        description=FINDING_TEXT["A.5.20"],
        recommendation="Roll out the contractual security annex at the next renewal.",
        workflow_state="validated",
    )
    f_minor2.requirements.set([iso_reqs["A.5.20"]])
    f_obs = Finding.objects.create(
        assessment=asm_iso, finding_type="observation", assessor=sofia, created_by=sofia,
        description="Time synchronisation relies on a single external NTP source.",
        workflow_state="validated",
    )
    f_obs.requirements.set([iso_reqs["A.8.17"]])
    f_improv = Finding.objects.create(
        assessment=asm_iso, finding_type="improvement", assessor=sofia, created_by=sofia,
        description="OT log sources are not yet consolidated on the SIEM.",
        workflow_state="validated",
    )
    f_improv.requirements.set([iso_reqs["A.8.15"]])
    f_strength = Finding.objects.create(
        assessment=asm_iso, finding_type="strength", assessor=sofia, created_by=sofia,
        description="Mature phishing simulation programme with steadily decreasing click rates.",
        workflow_state="validated",
    )
    f_strength.requirements.set([iso_reqs["A.6.3"]])

    # The register is not audit-only. These two exercise the other sources and
    # the clause 10.2 d) effectiveness record, which no audit finding shows.
    f_monitoring = Finding.objects.create(
        source="monitoring", finding_type="minor_nc", assessor=elise, created_by=elise,
        description=(
            "Quarterly privileged-access review was skipped for the Q2 window on "
            "the SCADA domain."
        ),
        recommendation="Re-run the review and add a calendar trigger owned by the OT lead.",
        effectiveness_reviewed_at=NOW - timedelta(days=21),
        effectiveness_reviewed_by=sofia,
        effectiveness_verdict="effective",
        workflow_state="validated",
    )
    f_monitoring.requirements.set([iso_reqs["A.5.18"]])
    f_complaint = Finding.objects.create(
        source="complaint", finding_type="observation", assessor=elise, created_by=elise,
        description=(
            "A customer reported receiving another customer's monthly consumption "
            "report; no personal data beyond the meter reference was exposed."
        ),
        recommendation="Add a recipient assertion to the report generation job.",
        effectiveness_reviewed_at=NOW - timedelta(days=7),
        effectiveness_reviewed_by=sofia,
        effectiveness_verdict="partially_effective",
        workflow_state="validated",
    )

    _phase("Action plans...")
    ap_ot_exercise = ComplianceActionPlan.objects.create(
        name="Run OT incident response exercises",
        description="Close the major non-conformity raised by the latest internal audit.",
        gap_description="Incident response has never been exercised on the industrial environment.",
        remediation_plan="Design an OT tabletop scenario, run it with the plant teams, capture lessons learned and update the runbooks.",
        priority="critical", owner=elise, created_by=elise,
        start_date=days_ago(58), target_date=days_ahead(64),
        progress_percentage=35, status="to_implement",
    )
    ap_ot_exercise.scopes.set([scope_ot])
    ap_ot_exercise.findings.set([f_major])
    ap_ot_exercise.requirements.set([iso_reqs["A.5.26"]])
    ap_ot_exercise.assignees.set([thomas, marc])
    c1 = ActionPlanComment.objects.create(
        action_plan=ap_ot_exercise, author=ines,
        content="Tabletop scenario drafted; waiting for a date with the plant operations team.",
    )
    ActionPlanComment.objects.create(
        action_plan=ap_ot_exercise, author=thomas, parent=c1,
        content="Proposed early next month, control room available on a Tuesday.",
    )

    ap_evidence = ComplianceActionPlan.objects.create(
        name="Retain access review evidence",
        gap_description="Quarterly access reviews leave no retained evidence.",
        remediation_plan="Introduce a signed review log stored in the GRC tool with a 3-year retention.",
        priority="high", owner=marc, created_by=ines,
        start_date=days_ago(88), target_date=days_ago(3),
        progress_percentage=80, status="implementation_to_validate",
    )
    ap_evidence.scopes.set([scope_it])
    ap_evidence.findings.set([f_minor1])
    ap_evidence.requirements.set([iso_reqs["A.5.18"]])
    ap_evidence.assignees.set([marc])

    ap_contracts = ComplianceActionPlan.objects.create(
        name="Add security clauses to supplier contracts",
        gap_description="Two supplier contracts lack security and audit clauses.",
        remediation_plan="Negotiate the standard security annex with TurbinTech and FacilEnergie at renewal.",
        priority="high", owner=ines, created_by=ines,
        start_date=days_ago(119), target_date=days_ago(29),
        progress_percentage=60, status="to_implement",
    )
    ap_contracts.scopes.set([scope_group])
    ap_contracts.findings.set([f_minor2])
    ap_contracts.requirements.set([iso_reqs["A.5.20"]])

    ap_ntp = ComplianceActionPlan.objects.create(
        name="Deploy redundant time sources",
        gap_description="Single NTP source for the whole infrastructure.",
        remediation_plan="Add a second independent NTP source and monitor drift.",
        priority="medium", owner=marc, created_by=marc,
        target_date=days_ahead(17), progress_percentage=10, status="to_validate",
    )
    ap_ntp.scopes.set([scope_it])
    ap_ntp.findings.set([f_obs])

    ap_siem_ot = ComplianceActionPlan.objects.create(
        name="Extend SIEM coverage to OT",
        gap_description="No centralised detection on industrial network segments.",
        remediation_plan="Deploy collection probes on OT segments and onboard sources to the managed SOC.",
        priority="high", owner=elise, created_by=elise,
        target_date=days_ahead(124), status="to_define",
    )
    ap_siem_ot.scopes.set([scope_ot])
    ap_siem_ot.findings.set([f_improv])

    ap_nis2_runbook = ComplianceActionPlan.objects.create(
        name="NIS2 incident reporting runbook",
        gap_description="The 24-hour early warning obligation cannot be met reliably today.",
        remediation_plan="Define the notification workflow, templates and on-call escalation to meet the 24h/72h deadlines.",
        priority="critical", owner=amelia, created_by=amelia,
        start_date=days_ago(48), target_date=days_ahead(6),
        progress_percentage=50, status="to_implement",
    )
    ap_nis2_runbook.scopes.set([scope_group])
    ap_nis2_runbook.requirements.set([nis2_reqs["NIS2-23.1"], nis2_reqs["NIS2-23.2"]])

    ap_historian_enc = ComplianceActionPlan.objects.create(
        name="Encrypt historian database at rest",
        gap_description="Telemetry historian stored unencrypted.",
        remediation_plan="Enable transparent data encryption and rotate keys via the HSM.",
        priority="high", owner=thomas, created_by=thomas,
        start_date=days_ago(147), target_date=days_ago(74),
        completion_date=days_ago(79), progress_percentage=100, status="closed",
    )
    ap_historian_enc.scopes.set([scope_ot])

    ap_mfa_contractors = ComplianceActionPlan.objects.create(
        name="Enforce MFA on contractor accounts",
        gap_description="Third-party maintenance accounts authenticated with passwords only.",
        remediation_plan="Issue hardware tokens to maintainers and enforce MFA on the VPN profile.",
        priority="high", owner=marc, created_by=marc,
        start_date=days_ago(164), target_date=days_ago(89),
        completion_date=days_ago(95), progress_percentage=100, status="closed",
    )
    ap_mfa_contractors.scopes.set([scope_it])

    ComplianceActionPlan.objects.create(
        name="Replace legacy metering gateway",
        gap_description="End-of-life gateway at the hydro station.",
        remediation_plan="Superseded by the OT segmentation programme which includes the replacement.",
        priority="medium", owner=thomas, created_by=thomas,
        target_date=days_ahead(94), status="cancelled",
    ).scopes.set([scope_ot])

    # A plan as its creation dialog leaves it : what is to be done, by whom,
    # how soon and for when. Its page asks for the gap and the remediation,
    # which its lifecycle waits for before the plan is submitted for validation.
    ComplianceActionPlan.objects.create(
        name="Roll out a password manager to the support teams",
        description="Decided at the last security committee; to be defined with the service desk.",
        priority="medium", owner=marc, created_by=elise,
        target_date=days_ahead(120), status="to_define",
    ).scopes.set([scope_it])

    # ------------------------------------------------------------------- risks
    _phase("Risk criteria, threats, vulnerabilities...")
    criteria = RiskCriteria.objects.create(
        name="Voltara corporate risk criteria (5x5)",
        description="Group-wide likelihood and impact scales with a 5-level risk grid.",
        acceptance_threshold=2, is_default=True, **approved(elise),
    )
    criteria.scopes.set([scope_group])
    for lvl, nm, desc in [
        (1, "Rare", "Not expected within 5 years"), (2, "Unlikely", "Could occur within 5 years"),
        (3, "Possible", "Could occur within a year"), (4, "Likely", "Expected within a year"),
        (5, "Almost certain", "Occurs several times a year"),
    ]:
        ScaleLevel.objects.create(criteria=criteria, scale_type="likelihood", level=lvl, name=nm, description=desc)
    for lvl, nm, desc in [
        (1, "Negligible", "No noticeable business effect"), (2, "Minor", "Limited, contained effect"),
        (3, "Moderate", "Degraded operations or local regulatory exposure"),
        (4, "Major", "Production losses, significant regulatory or financial impact"),
        (5, "Severe", "Safety impact, prolonged outage or existential financial impact"),
    ]:
        ScaleLevel.objects.create(criteria=criteria, scale_type="impact", level=lvl, name=nm, description=desc)
    for lvl, nm, color, treat in [
        (1, "Very low", "#4caf50", False), (2, "Low", "#8bc34a", False),
        (3, "Moderate", "#ffc107", False), (4, "High", "#ff9800", True),
        (5, "Critical", "#e53935", True),
    ]:
        RiskLevel.objects.create(criteria=criteria, level=lvl, name=nm, color=color, requires_treatment=treat)
    criteria.rebuild_risk_matrix()

    threat_objs = {}
    THREAT_META = {
        "Ransomware attack": ("human_external", "ransomware", 4),
        "Phishing and credential theft": ("human_external", "social_engineering", 5),
        "Compromise of remote access": ("human_external", "unauthorized_access", 4),
        "Supply chain compromise": ("human_external", "supply_chain", 3),
        "Insider data exfiltration": ("human_internal", "insider_threat", 2),
        "Denial of service on customer portal": ("human_external", "denial_of_service", 3),
        "Sabotage of industrial control systems": ("human_external", "sabotage", 2),
        "Accidental misconfiguration": ("human_internal", "human_error", 4),
        "Loss of key personnel": ("human_internal", "human_error", 3),
        "Datacenter power failure": ("technical", "power_failure", 2),
        "Flooding of hydro control room": ("natural", "water_damage", 1),
    }
    for name, ttype, desc in TBL["THREATS"]:
        origin, category, likelihood = THREAT_META[name]
        threat_objs[name] = Threat.objects.create(
            name=name, type=ttype, description=desc, origin=origin,
            category=category, typical_likelihood=likelihood, status="active",
            **approved(elise),
        )
        threat_objs[name].scopes.set([scope_group])
    Threat.objects.create(
        name="AI-assisted social engineering", type="deliberate",
        description="Voice cloning and tailored lures generated with AI tooling.",
        origin="human_external", category="social_engineering", typical_likelihood=3,
        status="active", workflow_state="pending", created_by=julien,
    ).scopes.set([scope_group])

    vuln_objs = {}
    VULN_META = {
        "Unpatched VPN gateway firmware": ("missing_patch", "confirmed", [sa_vpn]),
        "Legacy Windows hosts in OT network": ("obsolescence", "confirmed", [sa_scada]),
        "Weak password policy on historian database": ("weak_authentication", "confirmed", [sa_historian]),
        "Flat network between IT and OT": ("network_exposure", "confirmed", [sa_wan, sa_scada]),
        "Missing MFA on contractor accounts": ("weak_authentication", "mitigated", [sa_vpn]),
        "Outdated TLS configuration on customer portal": ("configuration_weakness", "confirmed", [sa_portal]),
        "Log4j in vendor monitoring appliance": ("third_party_dependency", "mitigated", [sa_metering]),
        "No offline backup for SCADA configuration": ("insufficient_backup", "identified", [sa_scada, sa_plc]),
    }
    for name, severity, cve, desc in TBL["VULNERABILITIES"]:
        category, status_value, affected = VULN_META[name]
        v = Vulnerability.objects.create(
            name=name, description=desc, category=category, severity=severity,
            cve_references=[cve] if cve else [],
            affected_asset_types=["server", "network_equipment"],
            remediation_guidance="Apply the vendor fix or the documented compensating control.",
            status=status_value, created_by=julien,
           
        )
        v.scopes.set([scope_group])
        v.affected_assets.set(affected)
        vuln_objs[name] = v

    _phase("Risk assessment and risks...")
    enterprise_assessment_date = months_ago(4)
    assessment = RiskAssessment.objects.create(
        name=f"{enterprise_assessment_date.year} Enterprise risk assessment",
        description="Annual ISO 27005 assessment of the group scope, feeding the treatment plan portfolio.",
        methodology="iso27005", assessment_date=enterprise_assessment_date,
        assessor=julien, risk_criteria=criteria, status="in_progress",
        next_review_date=days_ahead(3), created_by=julien,
    )
    assessment.scopes.set([scope_group])

    def mk_risk(name, desc, il, ii, cl, ci, rl, ri, decision, priority, status_value,
                owner, c=False, i=False, a=False, source="manual"):
        return Risk.objects.create(
            assessment=assessment, name=name, description=desc, risk_source=source,
            impact_confidentiality=c, impact_integrity=i, impact_availability=a,
            initial_likelihood=il, initial_impact=ii,
            current_likelihood=cl, current_impact=ci,
            residual_likelihood=rl, residual_impact=ri,
            treatment_decision=decision, risk_owner=owner, priority=priority,
            status=status_value, created_by=julien,
        )

    r_ransomware = mk_risk(
        "Ransomware encrypting corporate IT and propagating to OT",
        "A ransomware intrusion through phishing or the VPN spreads from office IT towards the supervision network.",
        4, 5, 4, 5, 2, 3, "mitigate", "critical", "treatment_in_progress", elise,
        c=True, i=True, a=True, source="iso27005_analysis",
    )
    r_scada = mk_risk(
        "Manipulation of SCADA setpoints via the flat IT/OT network",
        "An attacker reaching the OT segment alters production setpoints, forcing curtailment or equipment stress.",
        3, 5, 3, 5, 2, 4, "mitigate", "critical", "treatment_planned", thomas,
        i=True, a=True,
    )
    r_breach = mk_risk(
        "Customer personal data breach through the portal",
        "Exploitation of the customer portal exposes identity and consumption data of 240k customers.",
        4, 4, 3, 4, 2, 3, "mitigate", "high", "treatment_in_progress", amelia,
        c=True, source="iso27005_analysis",
    )
    r_phishing = mk_risk(
        "Credential theft through phishing campaigns",
        "Harvested credentials reused against the VPN and collaboration suite.",
        5, 3, 4, 3, 3, 2, "mitigate", "high", "treated", marc, c=True,
    )
    r_vpn = mk_risk(
        "Exploitation of the perimeter VPN gateway",
        "Remote code execution on the unpatched VPN appliance gives a foothold on the internal network.",
        4, 4, 3, 4, 2, 2, "mitigate", "high", "monitoring", marc, c=True, i=True,
    )
    r_mssp = mk_risk(
        "Compromise of the managed SOC provider",
        "A breach at the MSSP exposes detection blind spots and privileged tooling.",
        3, 4, 3, 4, 2, 3, "transfer", "medium", "evaluated", elise, c=True,
    )
    r_ddos = mk_risk(
        "Denial of service against the customer portal",
        "Volumetric attack makes self-service and invoicing unavailable.",
        3, 3, 2, 3, 2, 2, "mitigate", "medium", "treated", ines, a=True,
    )
    r_insider = mk_risk(
        "Insider exfiltration of trading positions",
        "An employee leaks forward positions to a competitor or broker.",
        2, 4, 2, 4, 2, 3, "mitigate", "medium", "analyzed", david, c=True,
    )
    r_power = mk_risk(
        "Extended power failure at the Roubaix datacenter",
        "Outage exceeding generator autonomy interrupts ERP and historian replication.",
        2, 4, 2, 4, 1, 3, "accept", "medium", "accepted", marc, a=True,
    )
    r_historian = mk_risk(
        "Failure of the single-instance plant historian",
        "Hardware or software failure loses telemetry needed for safe restart and forecasting.",
        3, 4, 3, 4, 2, 3, "mitigate", "high", "treatment_planned", thomas, a=True, i=True,
    )
    r_flood = mk_risk(
        "Flooding of the hydro station control room",
        "Seasonal flooding damages local control equipment.",
        1, 4, 1, 4, 1, 3, "accept", "low", "accepted", thomas, a=True,
    )
    r_keyperson = mk_risk(
        "Departure of key OT engineers",
        "Undocumented operational knowledge leaves with senior plant engineers.",
        3, 3, 3, 3, 2, 2, "mitigate", "medium", "evaluated", thomas, a=True,
    )
    Risk.objects.create(
        assessment=assessment, name="Quantum computing threat to current cryptography",
        description="Long-term exposure of archived encrypted data to future decryption.",
        risk_source="manual", initial_likelihood=1, initial_impact=3,
        treatment_decision="not_decided", risk_owner=elise, priority="low",
        status="identified", created_by=julien,
    )

    r_ransomware.affected_essential_assets.set([ea_billing, ea_custdata, ea_control])
    r_ransomware.affected_support_assets.set([sa_erp, sa_laptops, sa_scada])
    r_ransomware.linked_requirements.set([iso_reqs["A.8.13"], iso_reqs["A.8.7"]])
    r_scada.affected_essential_assets.set([ea_control, ea_telemetry])
    r_scada.affected_support_assets.set([sa_scada, sa_plc])
    r_scada.linked_requirements.set([iso_reqs["A.8.22"], vsb_reqs["VSB-2.3"]])
    r_breach.affected_essential_assets.set([ea_custdata])
    r_breach.affected_support_assets.set([sa_portal])
    r_breach.linked_requirements.set([gdpr_reqs["GDPR-32"], gdpr_reqs["GDPR-33"]])
    r_phishing.affected_support_assets.set([sa_collab, sa_vpn])
    r_vpn.affected_support_assets.set([sa_vpn])
    r_mssp.affected_support_assets.set([sa_siem])
    r_ddos.affected_essential_assets.set([ea_billing])
    r_ddos.affected_support_assets.set([sa_portal])
    r_insider.affected_essential_assets.set([ea_trading])
    r_power.affected_support_assets.set([sa_erp, sa_historian])
    r_historian.affected_essential_assets.set([ea_telemetry, ea_forecast])
    r_historian.affected_support_assets.set([sa_historian])
    r_flood.affected_support_assets.set([sa_metering])
    r_ransomware.review_date = days_ahead(2)
    r_ransomware.save()

    for threat_name, vuln_name, tl, ve, ic, ii, ia, controls, risk_link in [
        ("Ransomware attack", "Unpatched VPN gateway firmware", 4, 4, 4, 5, 5,
         "EDR on workstations, daily backups, e-mail filtering.", r_ransomware),
        ("Phishing and credential theft", "Missing MFA on contractor accounts", 4, 3, 4, 3, 3,
         "Awareness programme, phishing simulations, conditional access.", r_phishing),
        ("Sabotage of industrial control systems", "Flat network between IT and OT", 3, 4, 2, 5, 5,
         "Jump host for OT access, vendor VPN profiles.", r_scada),
        ("Compromise of remote access", "Weak password policy on historian database", 3, 3, 3, 4, 4,
         "VPN MFA for employees, network monitoring.", r_historian),
        ("Denial of service on customer portal", "Outdated TLS configuration on customer portal", 2, 3, 1, 2, 4,
         "CDN with rate limiting in front of the portal.", r_ddos),
        ("Flooding of hydro control room", "No offline backup for SCADA configuration", 2, 2, 1, 3, 4,
         "Flood barriers, raised equipment racks.", r_flood),
    ]:
        analysis = ISO27005Risk.objects.create(
            assessment=assessment, threat=threat_objs[threat_name],
            vulnerability=vuln_objs[vuln_name],
            threat_likelihood=tl, vulnerability_exposure=ve,
            impact_confidentiality=ic, impact_integrity=ii, impact_availability=ia,
            existing_controls=controls, risk=risk_link,
            created_by=julien,
        )
        analysis.affected_support_assets.set(list(risk_link.affected_support_assets.all()))

    _phase("Treatment plans and acceptances...")
    tp_segmentation = RiskTreatmentPlan.objects.create(
        risk=r_scada, name="IT/OT segmentation programme",
        description="Zone and conduit architecture per IEC 62443, with firewalls between office IT and plant networks.",
        treatment_type="mitigate", expected_residual_likelihood=2, expected_residual_impact=4,
        cost_estimate=Decimal("180000.00"), owner=thomas,
        start_date=days_ago(147), target_date=days_ahead(155),
        progress_percentage=45, status="in_progress", created_by=thomas,
    )
    for order, (desc, status_value, target) in enumerate([
        ("Design the zone and conduit model for all plants", "completed", days_ago(89)),
        ("Deploy segmentation firewalls at the wind farm", "in_progress", days_ahead(64)),
        ("Validate conduits and update network documentation", "planned", days_ahead(140)),
    ], 1):
        TreatmentAction.objects.create(
            treatment_plan=tp_segmentation, description=desc, owner=thomas,
            target_date=target, status=status_value, order=order,
            completion_date=days_ago(92) if status_value == "completed" else None,
        )
    tp_segmentation.related_action_plans.set([ap_siem_ot])

    tp_backup = RiskTreatmentPlan.objects.create(
        risk=r_ransomware, name="Backup hardening and immutable vault",
        description="Immutable copies for critical systems with quarterly restoration tests.",
        treatment_type="mitigate", expected_residual_likelihood=2, expected_residual_impact=3,
        cost_estimate=Decimal("60000.00"), owner=marc,
        start_date=days_ago(104), target_date=days_ahead(12),
        progress_percentage=70, status="in_progress", created_by=marc,
    )
    for order, (desc, status_value) in enumerate([
        ("Deploy the immutable vault appliance", "completed"),
        ("Onboard ERP and historian backup jobs", "in_progress"),
    ], 1):
        TreatmentAction.objects.create(
            treatment_plan=tp_backup, description=desc, owner=marc,
            status=status_value, order=order,
            completion_date=days_ago(40) if status_value == "completed" else None,
        )
    tp_backup.related_action_plans.set([ap_historian_enc])

    RiskTreatmentPlan.objects.create(
        risk=r_breach, name="Customer portal hardening",
        description="TLS uplift, dependency patching and a third-party penetration test.",
        treatment_type="mitigate", expected_residual_likelihood=2, expected_residual_impact=3,
        cost_estimate=Decimal("35000.00"), owner=ines,
        start_date=days_ago(118), target_date=days_ago(28),
        progress_percentage=80, status="overdue", created_by=ines,
    )
    RiskTreatmentPlan.objects.create(
        risk=r_phishing, name="Phishing-resistant MFA rollout",
        description="FIDO2 keys for privileged and finance users.",
        treatment_type="mitigate", expected_residual_likelihood=3, expected_residual_impact=2,
        cost_estimate=Decimal("28000.00"), owner=marc,
        start_date=days_ago(174), target_date=days_ago(59),
        completion_date=days_ago(61), progress_percentage=100,
        status="completed", created_by=marc,
    )
    RiskTreatmentPlan.objects.create(
        risk=r_mssp, name="MSSP contract security uplift",
        description="Extend the SOC 2 scope to OT monitoring and add breach notification clauses.",
        treatment_type="transfer", owner=elise,
        start_date=days_ahead(3), target_date=days_ahead(79),
        status="planned", created_by=elise,
    )

    RiskAcceptance.objects.create(
        risk=r_power, accepted_by=elise,
        justification="Generator autonomy covers 48 hours and a second feed is contracted for next year; further mitigation is disproportionate this year.",
        conditions="Quarterly generator tests; review on datacenter contract renewal.",
        valid_until=days_ahead(4), review_date=TODAY,
        status="active", created_by=marc,
    )
    RiskAcceptance.objects.create(
        risk=r_flood, accepted_by=elise,
        justification="Flood barriers installed last year reduce exposure; residual level within appetite.",
        conditions="Re-assess after any flood alert on the Romanche valley.",
        valid_until=days_ahead(276), review_date=days_ahead(170),
        status="active", created_by=thomas,
    )
    RiskAcceptance.objects.create(
        risk=r_historian, accepted_by=elise, accepted_at=NOW - timedelta(days=400),
        risk_level_at_acceptance=4,
        justification="Temporary acceptance pending the historian redundancy budget.",
        valid_until=days_ago(59), status="expired", created_by=thomas,
    )

    # ------------------------------------------------------------------- EBIOS
    _phase("EBIOS RM study...")
    ebios_assessment_date = days_ago(82)
    ebios = RiskAssessment.objects.create(
        name="EBIOS RM : SCADA & industrial operations",
        description="Strategic cycle covering the production fleet, workshops 0 to 3.",
        methodology="ebios_rm", assessment_date=ebios_assessment_date,
        assessor=julien, risk_criteria=criteria, status="in_progress",
        created_by=julien,
    )
    ebios.scopes.set([scope_ot])

    sf = ebios.ebios_study_framework
    sf.mission_statement = "Assess and treat cyber risks threatening the safe operation of the production fleet."
    sf.business_perimeter = "Electricity generation and plant maintenance activities."
    sf.technical_perimeter = "SCADA supervision, turbine PLCs, plant historian, vendor remote access."
    sf.temporal_perimeter = f"Strategic cycle {ebios_assessment_date.year}-{ebios_assessment_date.year + 1}."
    sf.assumptions = "No major SCADA upgrade during the study."
    sf.constraints = "Workshops must not interfere with plant operations."
    sf.expected_deliverables = f"Risk mapping, strategic scenarios, PACS input for the {ebios_assessment_date.year + 1} budget."
    sf.financial_envelope = Decimal("45000.00")
    sf.participants_external = [
        {"name": "C. Renard", "role": "EBIOS RM facilitator", "organization": "Astreinte Conseil"},
    ]
    sf.status = "validated"
    sf.save()
    sf.participants.set([elise, thomas, julien])
    sf.applicable_frameworks.set([fw_iso, fw_nis2])

    # Workshops 0 to 3 are closed, workshop 4 is under way : the study has its
    # strategic scenarios and is detailing the first one.
    for n in range(4):
        w = ebios.ebios_workshops.get(workshop_number=n, iteration_type="strategic", iteration_number=1)
        w.status = "validated"
        w.started_at = NOW - timedelta(days=75 - 15 * n)
        w.validated_by = elise
        w.validated_at = NOW - timedelta(days=65 - 15 * n)
        w.deliverables_summary = f"Workshop {n} deliverables reviewed and approved."
        w.save()
    w4 = ebios.ebios_workshops.get(workshop_number=4, iteration_type="strategic", iteration_number=1)
    w4.status = "in_progress"
    w4.started_at = NOW - timedelta(days=10)
    w4.save()

    sb = ebios.ebios_security_baseline
    sb.dic_summary = "Integrity and availability of production control rated 4/4; telemetry integrity rated 4."
    sb.status = "in_progress"
    sb.save()
    sb.business_values.set([act_generation, act_maintenance])
    sb.essential_assets.set([ea_control, ea_telemetry])
    sb.support_assets.set([sa_scada, sa_plc, sa_historian])
    sb.baseline_references.set([fw_iso, fw_vsb])

    fe_avail = FearedEvent.objects.create(
        baseline=sb, essential_asset=ea_control, dic_criterion="availability",
        name="Loss of production supervision",
        description="Operators lose visibility and control over the production fleet.",
        gravity_level=4, gravity_justification="Forced curtailment and safety exposure within minutes.",
        business_impacts={"operational": "Production halt", "financial": "Imbalance penalties"},
        order=1, **approved(elise),
    )
    fe_integrity = FearedEvent.objects.create(
        baseline=sb, essential_asset=ea_telemetry, dic_criterion="integrity",
        name="Tampering of SCADA telemetry",
        description="Falsified measurements hide unsafe operating conditions.",
        gravity_level=4, gravity_justification="Potential equipment damage and safety impact.",
        business_impacts={"human": "Safety hazard", "operational": "Wrong dispatch decisions"},
        order=2, **approved(elise),
    )
    fe_hist = FearedEvent.objects.create(
        baseline=sb, essential_asset=ea_telemetry, dic_criterion="availability",
        name="Unavailability of the telemetry historian",
        gravity_level=3, order=3, **approved(elise),
    )
    BaselineGap.objects.create(
        baseline=sb, reference_source="ISO 27002:2022 : 8.22 Segregation of networks",
        linked_requirement=iso_reqs["A.8.22"],
        description="No strict segregation between office IT and industrial control segments.",
        severity="critical", recommended_remediation="Implement the IEC 62443 zone and conduit model.",
        status="in_remediation", order=1, created_by=julien,
    ).affected_support_assets.set([sa_scada, sa_plc])
    BaselineGap.objects.create(
        baseline=sb, reference_source="IEC 62443-2-1 : asset inventory",
        description="No maintained inventory of PLC firmware versions across plants.",
        severity="medium", recommended_remediation="Automate firmware inventory collection during maintenance windows.",
        status="identified", order=2, created_by=julien,
    )

    rs_crime = RiskSource.objects.create(
        assessment=ebios, name="Organised cybercrime (ransomware operators)",
        description="Financially motivated groups targeting European utilities.",
        category="organized_crime", motivation_level=4, resources_level=3, activity_level=3,
        motivation_description="High ransom profitability in the energy sector.",
        is_retained=True, retention_justification="Most active threat on the sector per CERT reporting.",
        **approved(elise),
    )
    rs_state = RiskSource.objects.create(
        assessment=ebios, name="State-sponsored actor",
        description="Pre-positioning on energy infrastructure for geopolitical leverage.",
        category="state", motivation_level=3, resources_level=4, activity_level=2,
        is_retained=True, retention_justification="Documented campaigns against grid operators.",
        **approved(elise),
    )
    rs_hacktivist = RiskSource.objects.create(
        assessment=ebios, name="Hacktivist collective",
        category="activist", motivation_level=3, resources_level=2, activity_level=2,
        is_retained=True, **approved(elise),
    )
    RiskSource.objects.create(
        assessment=ebios, name="Isolated amateur",
        category="amateur", motivation_level=2, resources_level=1,
        is_retained=False, retention_justification="Capability too low against the OT perimeter.",
        **approved(elise),
    )

    ov_extortion = TargetedObjective.objects.create(
        risk_source=rs_crime, name="Extortion through production shutdown",
        description="Encrypt or disrupt supervision to force ransom payment.",
        category="lucrative", order=1, **approved(elise),
    )
    ov_extortion.targeted_essential_assets.set([ea_control])
    ov_extortion.targeted_feared_events.set([fe_avail])
    ov_preposition = TargetedObjective.objects.create(
        risk_source=rs_state, name="Pre-positioning for grid disruption",
        description="Silent persistent access to industrial control systems.",
        category="strategic", order=2, **approved(elise),
    )
    ov_preposition.targeted_essential_assets.set([ea_control, ea_telemetry])
    ov_preposition.targeted_feared_events.set([fe_integrity])
    ov_visibility = TargetedObjective.objects.create(
        risk_source=rs_hacktivist, name="Media-visible disruption",
        category="ideological", order=3, **approved(elise),
    )
    ov_visibility.targeted_feared_events.set([fe_hist])

    pair_crime = RiskSourceObjectivePair.objects.create(
        assessment=ebios, risk_source=rs_crime, targeted_objective=ov_extortion,
        relevance="critical", relevance_justification="Matches current ransomware tradecraft on utilities.",
        is_retained=True, retention_justification="Retained for workshop 3.", **approved(elise),
    )
    pair_state = RiskSourceObjectivePair.objects.create(
        assessment=ebios, risk_source=rs_state, targeted_objective=ov_preposition,
        relevance="high", is_retained=True, retention_justification="Retained for workshop 3.",
        **approved(elise),
    )
    RiskSourceObjectivePair.objects.create(
        assessment=ebios, risk_source=rs_hacktivist, targeted_objective=ov_visibility,
        relevance="medium", is_retained=False,
        retention_justification="Monitored; capability judged insufficient this cycle.",
        **approved(elise),
    )

    eco_vendor = EcosystemStakeholder.objects.create(
        assessment=ebios, name="TurbinTech remote maintenance",
        description="Permanent vendor access for turbine diagnostics and firmware updates.",
        category="subcontractor", supplier=sup_turbintech,
        dependency=4, penetration=4, maturity=2, trust=2,
        is_attack_vector=True,
        attack_vector_justification="Privileged standing access to PLCs from outside the perimeter.",
        **approved(elise),
    )
    eco_vendor.accessible_support_assets.set([sa_plc, sa_scada])
    eco_soc = EcosystemStakeholder.objects.create(
        assessment=ebios, name="SentinelWatch managed SOC",
        category="subcontractor", supplier=sup_sentinel,
        dependency=3, penetration=3, maturity=3, trust=3,
        **approved(elise),
    )
    eco_soc.accessible_support_assets.set([sa_siem])
    eco_grid = EcosystemStakeholder.objects.create(
        assessment=ebios, name="National grid operator interconnection",
        category="shared_infrastructure", stakeholder=sh_grid,
        dependency=4, penetration=2, maturity=3, trust=3,
        **approved(elise),
    )
    EcosystemStakeholder.objects.create(
        assessment=ebios, name="Facility services provider",
        category="other", supplier=sup_facil,
        dependency=1, penetration=2, maturity=2, trust=3,
        **approved(elise),
    )

    sts_ransom = StrategicScenario.objects.create(
        assessment=ebios, name="Ransomware on OT via the turbine vendor",
        description="Compromise of TurbinTech, pivot through the maintenance access, encryption of supervision and historian.",
        sr_ov_pair=pair_crime, gravity_level=4,
        gravity_justification="Loss of supervision across the wind fleet.",
        likelihood_level=3, likelihood_justification="Ecosystem stakeholder sits in the danger zone.",
        existing_security_measures="Vendor VPN profile, jump host, daily backups.",
        is_retained=True, **approved(elise),
    )
    sts_ransom.targeted_feared_events.set([fe_avail, fe_hist])
    for order, (desc, action, difficulty) in enumerate([
        ("Spear-phishing of TurbinTech maintenance engineers", "initial_access", "moderate"),
        ("Pivot through the vendor maintenance VPN to the plant network", "lateral_movement", "difficult"),
        ("Deployment of ransomware on supervision servers and historian", "disruption", "moderate"),
    ], 1):
        AttackPathStep.objects.create(
            scenario=sts_ransom, order=order, stakeholder=eco_vendor,
            description=desc, action_type=action, difficulty=difficulty,
            **approved(elise),
        )
    sts_state = StrategicScenario.objects.create(
        assessment=ebios, name="Pre-positioning through the grid interconnection",
        description="Long-term implant on dispatch-facing systems via the TSO data exchange.",
        sr_ov_pair=pair_state, gravity_level=4, likelihood_level=2,
        likelihood_justification="High capability actor, hardened interconnection.",
        is_retained=True, **approved(elise),
    )
    sts_state.targeted_feared_events.set([fe_integrity])
    for order, (desc, action, difficulty) in enumerate([
        ("Compromise of the data exchange gateway with the TSO", "initial_access", "very_difficult"),
        ("Stealth persistence and telemetry manipulation capability", "persistence", "difficult"),
    ], 1):
        AttackPathStep.objects.create(
            scenario=sts_state, order=order, stakeholder=eco_grid,
            description=desc, action_type=action, difficulty=difficulty,
            **approved(elise),
        )

    # Workshop 4, under way : the ransomware scenario detailed on the plant
    # systems. Its rows are still drafts, as the workshop is not closed. A
    # technique names its MITRE ATT&CK entry when the catalogue is installed
    # (a data migration seeds it), its own name otherwise.
    ops_ransom = OperationalScenario.objects.create(
        assessment=ebios, strategic_scenario=sts_ransom,
        name="Ransomware deployed through the maintenance access",
        description=(
            "A booby-trapped work order gives a foothold at TurbinTech; the maintenance access leads to the "
            "supervision servers, which are encrypted together with their backups."
        ),
        likelihood_v=3,
        likelihood_justification="Proven techniques and a permanent vendor access, whose sessions are not recorded yet.",
        existing_controls="Vendor VPN profile, jump host, daily backups.",
        created_by=thomas,
    )
    ops_ransom.targeted_support_assets.set([sa_scada, sa_historian])
    mitre = {technique.mitre_id: technique for technique in MitreAttackTechnique.objects.all()}
    for order, (mitre_id, name, desc, asset, difficulty, detection) in enumerate([
        ("T1566.001", "Spearphishing attachment",
         "A maintenance engineer of TurbinTech opens a booby-trapped work order.", None, "easy", "moderate"),
        ("T1078", "Valid accounts",
         "The stolen maintenance account opens the vendor remote access.", sa_vpn, "moderate", "difficult"),
        ("", "Abuse of the vendor remote maintenance tool",
         "The maintenance tool installed on the supervision servers runs the attacker's commands.",
         sa_scada, "moderate", "difficult"),
        ("T1490", "Inhibit system recovery",
         "The backups reachable from the supervision network are deleted.", sa_historian, "moderate", "easy"),
        ("T1486", "Data encrypted for impact",
         "The supervision servers and the historian are encrypted.", sa_scada, "easy", "trivial"),
    ], 1):
        technique = mitre.get(mitre_id)
        AttackTechnique.objects.create(
            scenario=ops_ransom, order=order, mitre_technique=technique,
            custom_name="" if technique else name, description=desc,
            targeted_support_asset=asset, difficulty=difficulty, detection_difficulty=detection,
            created_by=thomas,
        )

    # ------------------------------------------------------- management review
    _phase("Management reviews...")
    mr_closed_period_start = days_ago(362)
    mr_closed = ManagementReview.objects.create(
        title=f"{semester_label(mr_closed_period_start)} management review",
        description="Semi-annual ISO 27001 clause 9.3 review of the ISMS.",
        frequency="semiannual", period_start=mr_closed_period_start, period_end=days_ago(179),
        planned_date=days_ago(159), held_date=days_ago(159),
        location="Lyon HQ, board room", facilitator=elise, approver=david,
        next_review_date=days_ahead(12),
        summary="The ISMS is effective overall; OT monitoring and NIS2 readiness require investment.",
        agenda="Audit results; risk register evolution; objectives; resources.",
        minutes="The committee reviewed the audit programme, the risk register and approved two structuring decisions.",
        status="closed", created_by=elise,
    )
    mr_closed.scopes.set([scope_group])
    for user, role, attended in [
        (elise, "facilitator", True), (david, "decision_maker", True),
        (amelia, "contributor", True), (thomas, "contributor", True),
        (sofia, "observer", False),
    ]:
        ManagementReviewParticipant.objects.create(
            review=mr_closed, user=user, role=role, attended=attended,
        )
    ManagementReviewDecision.objects.create(
        review=mr_closed, category="resource_allocation", input_clause="f",
        title="Extend SOC monitoring to the OT perimeter",
        description="Allocate budget to deploy OT probes and onboard plant log sources to the managed SOC.",
        rationale="Detection coverage gap confirmed by the risk assessment and the internal audit.",
        owner=thomas, due_date=days_ahead(124), priority="high",
        status="in_progress", linked_action_plan=ap_siem_ot,
    )
    ManagementReviewDecision.objects.create(
        review=mr_closed, category="improvement", input_clause="g",
        title="Renew cyber insurance with extended OT coverage",
        description="Negotiate the renewed policy to cover production interruption from cyber events.",
        owner=david, due_date=days_ago(89), priority="medium",
        status="implemented", implemented_at=days_ago(105),
        implementation_evidence="Policy CY-2026-114 signed with OT business interruption rider.",
    )
    mr_next_period_start = days_ago(178)
    mr_next = ManagementReview.objects.create(
        title=f"{semester_label(mr_next_period_start)} management review",
        frequency="semiannual", period_start=mr_next_period_start, period_end=days_ago(2),
        planned_date=days_ahead(12), facilitator=elise, approver=david,
        agenda="Internal audit results; certification readiness; NIS2 programme; KPI review.",
        status="planned", created_by=elise,
    )
    mr_next.scopes.set([scope_group])

    # --------------------------------------------------------------- indicators
    _phase("Indicators and measurements...")
    month_offsets = [330, 300, 270, 240, 210, 180, 150, 120, 90, 60, 30, 0]

    def seed_indicator(name, desc, unit, series_key, operator, threshold, ind_type="technical",
                       owner=None, objectives=None, fmt="number"):
        kwargs = dict(
            name=name, description=desc, indicator_type=ind_type,
            collection_method="manual", format=fmt, unit=unit,
            review_frequency="monthly", first_review_date=TODAY + timedelta(days=19),
            status="active", owner=owner or elise, **approved(elise),
        )
        if operator == "above":
            kwargs.update(critical_threshold_operator="above",
                          critical_threshold_value=str(threshold),
                          critical_threshold_max=float(threshold))
        else:
            kwargs.update(critical_threshold_operator="below",
                          critical_threshold_value=str(threshold),
                          critical_threshold_min=float(threshold))
        ind = Indicator.objects.create(**kwargs)
        ind.scopes.set([scope_group])
        if objectives:
            ind.linked_objectives.set(objectives)
        series = TBL["INDICATOR_SERIES"][series_key]
        for offset, value in zip(month_offsets[:-1], series[:-1]):
            IndicatorMeasurement.objects.create(
                indicator=ind, value=str(value),
                recorded_at=NOW - timedelta(days=offset), recorded_by=elise,
            )
        ind.record_measurement(str(series[-1]), recorded_by=elise)
        return ind

    ind_phishing = seed_indicator(
        "Phishing click rate", "Click rate observed during monthly phishing simulations.",
        "%", "phishing_click_rate", "above", 10, ind_type="organizational",
        objectives=[obj_phishing],
    )
    ind_mfa = seed_indicator(
        "MFA coverage on privileged accounts", "Share of privileged accounts enrolled in MFA.",
        "%", "mfa_coverage", "below", 90, objectives=[obj_mfa],
    )
    ind_patch = seed_indicator(
        "Critical patch latency", "Median days between critical patch release and deployment.",
        "days", "patch_latency_days", "above", 30,
    )
    ind_incidents = seed_indicator(
        "Security incidents per month", "Confirmed incidents handled by the SOC.",
        "incidents", "incidents_per_month", "above", 6, ind_type="organizational",
    )
    ind_backup = seed_indicator(
        "Backup success rate", "Share of backup jobs completed successfully over the month.",
        "%", "backup_success_rate", "below", 95,
    )
    ind_mttr = seed_indicator(
        "SOC mean time to respond", "Average hours from alert to containment.",
        "hours", "soc_mttr_hours", "above", 24,
    )

    predefined = []
    for name, source, parameter in [
        ("Global compliance rate", "global_compliance_rate", ""),
        ("Risk treatment rate", "risk_treatment_rate", ""),
        ("Objective progress", "objective_progress", ""),
        ("Mandatory roles coverage", "mandatory_roles_coverage", ""),
    ]:
        ind = Indicator.objects.create(
            name=name, indicator_type="organizational", collection_method="internal",
            format="number", unit="%", is_internal=True, internal_source=source,
            internal_source_parameter=parameter, review_frequency="monthly",
            first_review_date=TODAY + timedelta(days=19), status="active", owner=elise,
            **approved(elise),
        )
        ind.scopes.set([scope_group])
        value = float(ind.compute_internal_value())
        for offset, delta in [(120, -9), (90, -6), (60, -4), (30, -2)]:
            IndicatorMeasurement.objects.create(
                indicator=ind, value=str(round(max(0.0, value + delta), 1)),
                recorded_at=NOW - timedelta(days=offset), recorded_by=elise,
            )
        ind.record_measurement(str(round(value, 1)), recorded_by=elise)
        predefined.append(ind)

    elise.dashboard_indicators = [str(i.pk) for i in predefined + [
        ind_phishing, ind_mfa, ind_patch, ind_incidents, ind_backup, ind_mttr]]
    elise.dashboard_indicator_charts = [str(i.pk) for i in [
        ind_phishing, ind_mfa, ind_patch, ind_backup, ind_mttr]]

    # Curated default dashboard (captured from the demo dashboard): overall
    # compliance, a row of KPI indicator tiles, the analytics widgets, and the
    # Ask Cairn briefing in the rail. The indicator widgets are bound to the
    # seeded indicators (the exact set / order is just an example) so the layout
    # is valid on a fresh seed.
    _dash_indicators = (predefined + [
        ind_phishing, ind_mfa, ind_patch, ind_incidents, ind_backup, ind_mttr])[:8]
    _indicator_widgets = [
        {"key": f"indicator-{ind.pk}", "id": "indicator", "size": "1x1", "zone": "main",
         "visible": True, "params": {"indicator": str(ind.pk), "show_chart": True}}
        for ind in _dash_indicators
    ]
    elise.dashboard_layout = [
        {"key": "overall_compliance", "id": "overall_compliance", "size": "4x1", "zone": "main", "visible": True, "params": {"show_target": True, "target": 90}},
        *_indicator_widgets,
        {"key": "ongoing_audits", "id": "ongoing_audits", "size": "1x2", "zone": "main", "visible": False, "params": {}},
        {"key": "active_objectives", "id": "active_objectives", "size": "2x3", "zone": "main", "visible": True, "params": {"sort": "default", "order": []}},
        {"key": "compliance_by_framework", "id": "compliance_by_framework", "size": "2x3", "zone": "main", "visible": True, "params": {"sort": "default", "order": []}},
        {"key": "risk_treatment_flow", "id": "risk_treatment_flow", "size": "4x3", "zone": "main", "visible": True, "params": {}},
        {"key": "risk_matrix_current", "id": "risk_matrix_current", "size": "2x3", "zone": "main", "visible": True, "params": {}},
        {"key": "risk_matrix_residual", "id": "risk_matrix_residual", "size": "2x3", "zone": "main", "visible": True, "params": {}},
        {"key": "upcoming_deadlines", "id": "upcoming_deadlines", "size": "1x2", "zone": "rail_top", "visible": False, "params": {}},
        {"key": "priority_risks", "id": "priority_risks", "size": "1x2", "zone": "rail_top", "visible": False, "params": {}},
        {"key": "ask_cairn", "id": "ask_cairn", "size": "2x2", "zone": "rail_top", "visible": True, "params": {}},
    ]
    elise.save()

    # ========================================================== incidents (m6)
    # Module 6 : the A.5.24 procedure of record, the reporting catalogue every
    # statutory clock is derived from, the A.6.8 register of reported events and
    # three incident files - one closed, one live, one exercise.
    #
    # Every governed row below reaches its step through
    # `transition_to(..., enforce_permission=False)`, never by assigning
    # `workflow_state`. A row written straight into a domain step keeps the step
    # but carries no `core.LifecycleEvent`, so the stepper, the chronology and
    # every report would read empty on the very dataset the demo exists to show.
    #
    # The process clocks the lifecycle owns (`declared_at`, `contained_at`,
    # `sealed_at`, `held_at`, ...) are pre-filled on the instance *before* the
    # transition that stamps them : RG-INC-12 stamps them only when they are
    # blank, so a seeded file keeps a plausible historical chronology instead of
    # collapsing every phase onto the second the seed ran, while the transition
    # itself stays a real, recorded one.
    _phase("Incident response plan and reporting catalogue...")

    irp = IncidentResponsePlan.objects.create(
        name="Voltara incident response plan",
        purpose=(
            "Detect, assess, contain and learn from information security "
            "incidents affecting corporate IT, industrial operations and "
            "customer services, and discharge every reporting duty the group "
            "owes within the statutory delay."
        ),
        procedure=(
            "1. Report : anyone reports an event through the service desk, the "
            "SOC hotline or the anonymous form.\n"
            "2. Assess : the duty incident lead performs the A.5.25 assessment "
            "within four working hours and decides event, weakness or "
            "incident.\n"
            "3. Respond : the incident manager runs containment, eradication "
            "and recovery, and records every step in the incident file.\n"
            "4. Notify : the DPO and the CISO decide each regulatory "
            "obligation, file it and keep the receipt.\n"
            "5. Learn : a post-incident review is held within fifteen days of "
            "recovery, and its corrective actions are tracked as action plans."
        ),
        classification_scale=(
            "Critical : loss of supervision or of production on a plant, or a "
            "confirmed breach affecting more than 10 000 data subjects.\n"
            "High : degraded production, compromise of an internet-facing "
            "service, or a confirmed personal data breach.\n"
            "Medium : contained compromise of a workstation or an account, no "
            "service impact.\n"
            "Low : single-user event with no data and no service impact."
        ),
        escalation_matrix=(
            "Critical : CISO and Executive Committee within 1 hour, crisis "
            "cell convened.\n"
            "High : CISO within 2 hours, CIO within 4 hours, DPO within 4 "
            "hours whenever personal data is involved.\n"
            "Medium : incident lead, CISO in the daily brief.\n"
            "Low : service desk, weekly summary."
        ),
        reporting_channels=(
            "Service desk (extension 4000), SOC hotline 24/7, "
            "security@voltara.example, and the anonymous reporting form "
            "published on the intranet, which records no reporter identity "
            "(A.6.8)."
        ),
        evidence_procedure=(
            "Acquire before you remediate. Images and log extracts are taken "
            "with a write blocker or a documented read-only export, hashed "
            "with SHA-256 at acquisition, sealed in Cairn and held in the "
            "Roubaix evidence safe. Every handover is recorded in the chain of "
            "custody with the name of the person receiving custody (A.5.28)."
        ),
        lessons_learned_procedure=(
            "Every incident closes on an approved post-incident review. Root "
            "causes feed the risk register, corrective actions are raised on "
            "the clause 10.2 register as action plans, and their effectiveness "
            "is verified on a scheduled date (A.5.27)."
        ),
        applicable_regimes=[
            NotificationRegime.NIS2_EARLY_WARNING,
            NotificationRegime.NIS2_NOTIFICATION,
            NotificationRegime.CONTRACTUAL_CUSTOMER,
        ],
        owner=elise, approved_by=david,
        approved_at=months_ago(7), effective_from=months_ago(7),
        review_date=months_ahead(5),
        created_by=elise,
    )
    irp.scopes.set([scope_group, scope_it, scope_ot, scope_cust])
    irp.responsible_roles.set([role_ciso, role_dpo, role_soc, role_irl])
    irp.linked_requirements.set([
        iso_reqs["A.5.24"], iso_reqs["A.5.25"], iso_reqs["A.5.26"],
        iso_reqs["A.5.27"], iso_reqs["A.5.28"], iso_reqs["A.6.8"],
        nis2_reqs["NIS2-21.b"], gdpr_reqs["GDPR-33"],
    ])
    irp.put_into_force(
        elise,
        comment="Approved by the CIO and issued as the procedure of record.",
    )

    auth_cnil = ReportingAuthority.objects.create(
        name="Commission nationale de l'informatique et des libertes",
        short_name="CNIL",
        authority_type=AuthorityType.SUPERVISORY_AUTHORITY,
        primary_regime=NotificationRegime.GDPR_ART33_AUTHORITY,
        additional_regimes=[
            NotificationRegime.GDPR_ART34_DATA_SUBJECT,
            NotificationRegime.EPRIVACY,
        ],
        jurisdiction_country="France",
        portal_url="https://notifications.cnil.fr/",
        contact_phone="+33 1 53 73 22 22",
        notification_language="fr",
        procedure=(
            "Filed on the online notification portal by the DPO, who holds the "
            "account. The form asks for the Art. 33(3)(a) to (d) content and "
            "returns a receipt number immediately; that receipt is registered "
            "as evidence on the incident. Phased provision under Art. 33(4) is "
            "filed as a follow-up on the same receipt number. No filing by "
            "e-mail is accepted."
        ),
        created_by=amelia,
    )
    put_in_force(
        auth_cnil, elise,
        comment="Authority of record for personal data breaches in France.",
    )

    auth_anssi = ReportingAuthority.objects.create(
        name="Agence nationale de la securite des systemes d'information",
        short_name="ANSSI",
        authority_type=AuthorityType.CSIRT,
        primary_regime=NotificationRegime.NIS2_EARLY_WARNING,
        additional_regimes=[
            NotificationRegime.NIS2_NOTIFICATION,
            NotificationRegime.NIS2_INTERMEDIATE,
            NotificationRegime.NIS2_FINAL,
            NotificationRegime.CERT_CSIRT,
        ],
        jurisdiction_country="France",
        portal_url="https://www.cert.ssi.gouv.fr/",
        contact_email="cert-fr@ssi.gouv.fr",
        notification_language="fr",
        procedure=(
            "The 24-hour early warning is filed on the portal by the CISO or "
            "the duty incident lead, who both hold accounts. The 72-hour "
            "notification updates the same case reference, and the final "
            "report is due one month after it. Out of hours, the CERT-FR duty "
            "line is called first and the portal entry is completed afterwards."
        ),
        created_by=elise,
    )
    put_in_force(
        auth_anssi, elise,
        comment="Competent authority and CSIRT of record for NIS2 filings.",
    )

    # Left in draft on purpose : `ReportingAuthority.usable()` reads
    # `reportable()`, so this row is visible in the catalogue and cannot yet be
    # cited by an obligation. A half-checked legal contact must not start a
    # 24-hour clock.
    ReportingAuthority.objects.create(
        name="Commission de regulation de l'energie",
        short_name="CRE",
        authority_type=AuthorityType.SECTOR_REGULATOR,
        primary_regime=NotificationRegime.SECTOR_REGULATOR,
        jurisdiction_country="France",
        portal_url="https://www.cre.fr/",
        procedure=(
            "Sector reporting channel being confirmed with the regulator "
            "before the entry is put into force."
        ),
        created_by=ines,
    )

    tpl_gdpr33 = ReportingObligationTemplate.objects.create(
        name="GDPR Art. 33(1) notification (72h) - CNIL",
        authority=auth_cnil,
        regime=NotificationRegime.GDPR_ART33_AUTHORITY,
        recipient_kind=NotificationRecipientKind.SUPERVISORY_AUTHORITY,
        legal_reference="GDPR Art. 33(1)",
        content_requirements=(
            "Nature of the breach, categories and approximate number of data "
            "subjects and of records concerned, DPO contact, likely "
            "consequences, and measures taken or proposed (Art. 33(3)(a) to "
            "(d)). Where the information cannot be provided at once it may be "
            "provided in phases under Art. 33(4)."
        ),
        clock_anchor=ClockAnchor.AWARENESS_AT, clock_hours=72,
        jurisdiction_country="France",
        requires_personal_data=True,
        order=10, created_by=amelia,
    )
    put_in_force(tpl_gdpr33, elise, comment="Reviewed with counsel.")

    tpl_gdpr34 = ReportingObligationTemplate.objects.create(
        name="GDPR Art. 34 communication to data subjects - high risk",
        regime=NotificationRegime.GDPR_ART34_DATA_SUBJECT,
        recipient_kind=NotificationRecipientKind.DATA_SUBJECT,
        legal_reference="GDPR Art. 34(1)",
        content_requirements=(
            "In clear and plain language : the nature of the breach, the DPO "
            "contact, the likely consequences and the measures taken, together "
            "with the advice to data subjects on how to protect themselves "
            "(Art. 34(2))."
        ),
        no_fixed_deadline=True,
        jurisdiction_country="France",
        requires_personal_data=True, requires_high_risk=True,
        order=20, created_by=amelia,
    )
    put_in_force(
        tpl_gdpr34, elise,
        comment=(
            "Fires only on a recorded high risk to rights and freedoms; an "
            "undetermined verdict never generates it."
        ),
    )

    tpl_nis2_ew = ReportingObligationTemplate.objects.create(
        name="NIS2 early warning (24h) - ANSSI",
        authority=auth_anssi,
        regime=NotificationRegime.NIS2_EARLY_WARNING,
        recipient_kind=NotificationRecipientKind.CSIRT,
        legal_reference="NIS2 Art. 23(4)(a)",
        content_requirements=(
            "Whether the incident is suspected of being caused by an unlawful "
            "or malicious act, and whether it may have a cross-border impact."
        ),
        clock_anchor=ClockAnchor.AWARENESS_AT, clock_hours=24,
        jurisdiction_country="France",
        min_severity=Criticality.HIGH, requires_significant=True,
        order=1, created_by=elise,
    )
    put_in_force(tpl_nis2_ew, elise, comment="Aligned with the ANSSI guidance.")

    tpl_nis2_notif = ReportingObligationTemplate.objects.create(
        name="NIS2 incident notification (72h) - ANSSI",
        authority=auth_anssi,
        regime=NotificationRegime.NIS2_NOTIFICATION,
        recipient_kind=NotificationRecipientKind.CSIRT,
        legal_reference="NIS2 Art. 23(4)(b)",
        content_requirements=(
            "An initial assessment of the incident, including its severity and "
            "impact, and the indicators of compromise where they are available."
        ),
        clock_anchor=ClockAnchor.AWARENESS_AT, clock_hours=72,
        jurisdiction_country="France",
        min_severity=Criticality.HIGH, requires_significant=True,
        order=2, created_by=elise,
    )
    put_in_force(tpl_nis2_notif, elise, comment="Aligned with the ANSSI guidance.")

    tpl_nis2_final = ReportingObligationTemplate.objects.create(
        name="NIS2 final report (one month) - ANSSI",
        authority=auth_anssi,
        regime=NotificationRegime.NIS2_FINAL,
        recipient_kind=NotificationRecipientKind.CSIRT,
        legal_reference="NIS2 Art. 23(4)(d)",
        content_requirements=(
            "A detailed description of the incident, its severity and impact, "
            "the type of threat or root cause, the mitigation measures applied "
            "and their outcome, and any cross-border impact."
        ),
        clock_anchor=ClockAnchor.PREVIOUS_STAGE, clock_hours=720,
        depends_on_regime=NotificationRegime.NIS2_NOTIFICATION,
        jurisdiction_country="France",
        min_severity=Criticality.HIGH, requires_significant=True,
        order=3, created_by=elise,
    )
    put_in_force(
        tpl_nis2_final, elise,
        comment=(
            "One month counted from the filing of the 72-hour notification, "
            "not from awareness."
        ),
    )

    # ------------------------------------------------- the A.6.8 register
    _phase("Security events and incident files...")

    def obligation_for(incident, regime):
        """The obligation an incident carries under one regime."""
        return incident.notifications.get(regime=regime)

    # --- INCD : customer portal exposed invoices across accounts ----------
    # Reported by a customer, promoted through the A.5.25 assessment, run to
    # closure with its chronology, its evidence, its GDPR qualification and its
    # notification file. The legal clock runs from awareness, which postdates
    # the technical detection by the fifteen hours the qualification took, and
    # the CNIL filing is 24 hours late : a register where nothing is ever late
    # teaches nothing.
    inc1_detected = NOW - timedelta(days=6, hours=3)
    inc1_awareness = inc1_detected + timedelta(hours=15)

    ev_portal = SecurityEvent.report(
        ines,
        title="Customer sees another account's invoice in the portal",
        description=(
            "A customer called the service desk : after logging in to the "
            "self-service portal and opening an invoice from the history "
            "list, the PDF displayed the name, address and consumption of "
            "another customer. The caller reproduced it twice while on the "
            "phone."
        ),
        event_class=SecurityEventClass.EVENT,
        category=ThreatCategory.DATA_BREACH,
        detection_source=DetectionSource.CUSTOMER_REPORT,
        source_reference="SD-2026-4471",
        occurred_at=NOW - timedelta(days=13),
        detected_at=inc1_detected,
        reported_at=inc1_detected + timedelta(hours=2),
        reporter_label="Customer, contract 4471-88 (via the service desk)",
    )
    ev_portal.scopes.set([scope_group, scope_cust])
    ev_portal.affected_support_assets.set([sa_portal])
    ev_portal.affected_essential_assets.set([ea_custdata, ea_billing])
    ev_portal.affected_sites.set([site_dc])
    ev_portal.assessed_at = inc1_detected + timedelta(hours=3)
    ev_portal.assessed_by = elise
    ev_portal.transition_to(
        EVENT_STEP_UNDER_ASSESSMENT, elise, enforce_permission=False,
    )
    ev_portal.assessment_notes = (
        "Reproduced on the pre-production copy of release 4.12.1 : the "
        "invoice download endpoint resolves the document identifier without "
        "checking that it belongs to the authenticated contract. Personal data "
        "of other customers is readable, so this is an incident and the DPO "
        "was engaged the same evening."
    )
    ev_portal.save()

    inc_portal = ev_portal.promote_to_incident(
        elise,
        "Confirmed as an incident : broken object-level authorisation on the "
        "invoice endpoint, personal data of other customers readable.",
        enforce_permission=False,
        title="Customer portal exposed invoices across accounts",
        summary=(
            "Release 4.12.1 of the customer portal shipped an invoice "
            "download endpoint with no ownership check. Between the release "
            "and the fix, 1 842 invoices belonging to 1 214 customers could be "
            "opened by another authenticated customer; the access logs show 15 "
            "were actually opened, by 3 customers, all of whom reported it. "
            "The endpoint was disabled and patched within five hours of the "
            "DPO qualifying the report, the CNIL was notified and the affected "
            "customers were informed."
        ),
        severity=Criticality.HIGH,
        tlp=TrafficLightProtocol.AMBER,
        confidentiality_impact=True,
        personal_data_involved=True,
        awareness_at=inc1_awareness,
        awareness_justification=(
            "The call reached the service desk at 18:40 and was handled as a "
            "functional defect overnight. The group became aware within the "
            "meaning of Art. 33(1) the following morning, when the DPO "
            "qualified the report as a possible personal data breach after the "
            "defect was reproduced."
        ),
        declared_at=inc1_detected + timedelta(hours=3, minutes=10),
        estimated_cost=Decimal("48000.00"),
        response_plan=irp,
        incident_manager=marc,
    )
    inc_portal.is_significant = False
    inc_portal.significance_determined_at = inc1_awareness + timedelta(hours=2)
    inc_portal.significance_justification = (
        "No effect on the continuity of an essential service : the exposure "
        "was confined to the customer self-service portal, production, "
        "dispatch and metering were unaffected, and none of the thresholds of "
        "the NIS2 implementing act is met."
    )
    inc_portal.cross_border_impact = False
    inc_portal.cross_border_justification = (
        "Every affected customer holds a French supply contract billed by the "
        "French entity; no user or entity in another Member State is affected."
    )
    inc_portal.suspected_malicious = False
    inc_portal.suspected_malicious_justification = (
        "The exposure was caused by a defective authorisation check introduced "
        "in release 4.12.1. No credential abuse, no enumeration pattern and "
        "no bulk download appears in the access logs."
    )
    inc_portal.triaged_at = inc1_awareness + timedelta(minutes=30)
    inc_portal.save()
    inc_portal.affected_suppliers.set([sup_cloudnord])
    inc_portal.affected_activities.set([act_billing])
    inc_portal.threats.set([threat_objs["Accidental misconfiguration"]])
    inc_portal.realised_risks.set([r_breach])
    inc_portal.linked_requirements.set([
        iso_reqs["A.5.26"], gdpr_reqs["GDPR-32"], gdpr_reqs["GDPR-33"],
    ])
    # Triage : fixes the classification and the accountable responder, opens
    # the GDPR qualification and instantiates the notification obligations.
    inc_portal.transition_to(
        INCIDENT_STEP_TRIAGED, elise, enforce_permission=False,
    )
    inc_portal.transition_to(
        INCIDENT_STEP_INVESTIGATING, marc, enforce_permission=False,
    )

    # The duplicate : a second customer noticed the same defect independently.
    # Recorded as its own report and linked, never merged : the A.6.8 register
    # counts reports, not defects.
    ev_portal_dup = SecurityEvent.report(
        ines,
        title="Second customer reports another account's invoice in the portal",
        description=(
            "A second customer reported the same behaviour on the invoice "
            "history page, with a screenshot of the PDF header."
        ),
        event_class=SecurityEventClass.EVENT,
        category=ThreatCategory.DATA_BREACH,
        detection_source=DetectionSource.CUSTOMER_REPORT,
        source_reference="SD-2026-4478",
        detected_at=inc1_detected + timedelta(hours=16),
        reported_at=inc1_detected + timedelta(hours=16, minutes=30),
        reporter_label="Customer, contract 5120-03 (via the portal contact form)",
        duplicate_of=ev_portal,
    )
    ev_portal_dup.scopes.set([scope_group, scope_cust])
    ev_portal_dup.affected_support_assets.set([sa_portal])
    ev_portal_dup.assessed_at = inc1_detected + timedelta(hours=17)
    ev_portal_dup.assessed_by = ines
    ev_portal_dup.transition_to(
        EVENT_STEP_UNDER_ASSESSMENT, ines, enforce_permission=False,
    )
    ev_portal_dup.transition_to(
        EVENT_STEP_DISCARDED, ines, enforce_permission=False,
        comment=(
            f"Same defect as {ev_portal.reference}, already promoted and being "
            f"handled as {inc_portal.reference}. Linked as a duplicate rather "
            "than merged, so the second report keeps its own reporting delay. "
            "The customer was called back the same morning."
        ),
    )

    # --- INCD : vendor remote maintenance path compromised ---------------
    # Notified by the turbine vendor, significant within the meaning of NIS2,
    # still being investigated. This is the file that carries the live
    # statutory clocks and the staged final report.
    inc2_detected = NOW - timedelta(days=2, hours=14)

    ev_vendor = SecurityEvent.report(
        elise,
        title="TurbinTech notifies a compromise of its remote maintenance platform",
        description=(
            "TurbinTech's CSIRT notified all customers that an attacker held "
            "valid operator credentials on its remote maintenance platform for "
            "at least nine days, and that sessions towards customer sites were "
            "opened from an address the vendor does not recognise. Voltara is "
            "named among the sites reached."
        ),
        event_class=SecurityEventClass.EVENT,
        category=ThreatCategory.SUPPLY_CHAIN,
        detection_source=DetectionSource.SUPPLIER_NOTIFICATION,
        source_reference="TT-CSIRT-2026-0092",
        occurred_at=NOW - timedelta(days=11, hours=6),
        detected_at=inc2_detected,
        reported_at=inc2_detected + timedelta(minutes=25),
        reporter_label="TurbinTech CSIRT",
        reported_by_supplier=sup_turbintech,
    )
    ev_vendor.scopes.set([scope_group, scope_ot])
    ev_vendor.affected_support_assets.set([sa_vpn, sa_scada, sa_plc])
    ev_vendor.affected_essential_assets.set([ea_control, ea_telemetry])
    ev_vendor.affected_sites.set([site_wind])
    ev_vendor.assessed_at = inc2_detected + timedelta(minutes=40)
    ev_vendor.assessed_by = thomas
    ev_vendor.transition_to(
        EVENT_STEP_UNDER_ASSESSMENT, thomas, enforce_permission=False,
    )
    ev_vendor.assessment_notes = (
        "The vendor's indicators of compromise match two maintenance sessions "
        "towards the Normandy control room, outside any scheduled maintenance "
        "window. The sessions used a contractor account with no MFA. Treated "
        "as an incident on the supervision perimeter until proven otherwise."
    )
    ev_vendor.save()

    inc_vendor = ev_vendor.promote_to_incident(
        elise,
        "Confirmed as an incident : two unscheduled vendor sessions reached "
        "the Normandy control room network with a contractor account.",
        enforce_permission=False,
        title="Vendor remote maintenance path into the wind farm SCADA compromised",
        summary=(
            "The turbine vendor's remote maintenance platform was compromised "
            "and used to open two unscheduled sessions towards the Normandy "
            "control room. The tunnel was closed and the vendor VLAN isolated "
            "within two hours, which cost nine hours of remote supervision. "
            "The investigation into what was reached on the OT segment is "
            "ongoing."
        ),
        severity=Criticality.CRITICAL,
        tlp=TrafficLightProtocol.AMBER_STRICT,
        confidentiality_impact=True,
        integrity_impact=True,
        availability_impact=True,
        declared_at=inc2_detected + timedelta(minutes=45),
        outage_duration=timedelta(hours=9, minutes=20),
        estimated_cost=Decimal("125000.00"),
        response_plan=irp,
        incident_manager=thomas,
        origin_supplier=sup_turbintech,
    )
    inc_vendor.is_significant = True
    inc_vendor.significance_determined_at = inc2_detected + timedelta(hours=1)
    inc_vendor.significance_justification = (
        "Unauthorised access to the supervision network of a 48-turbine farm "
        "connected to the transmission grid, with a nine-hour loss of remote "
        "supervision. Significant under NIS2 Art. 23(3) : the incident is "
        "capable of causing severe operational disruption of an essential "
        "service."
    )
    inc_vendor.cross_border_impact = True
    inc_vendor.cross_border_justification = (
        "TurbinTech operates the same maintenance platform for wind farms in "
        "Germany and Denmark and has notified those customers, so entities in "
        "more than one Member State are affected by the same compromise."
    )
    inc_vendor.suspected_malicious = True
    inc_vendor.suspected_malicious_justification = (
        "Valid vendor credentials used outside every scheduled maintenance "
        "window, from an address the vendor does not recognise, followed by "
        "port scanning of the control room subnet."
    )
    inc_vendor.triaged_at = inc2_detected + timedelta(hours=1, minutes=30)
    inc_vendor.save()
    inc_vendor.affected_suppliers.set([sup_turbintech, sup_sentinel])
    inc_vendor.affected_activities.set([act_generation, act_maintenance])
    inc_vendor.threats.set([
        threat_objs["Supply chain compromise"],
        threat_objs["Compromise of remote access"],
    ])
    inc_vendor.exploited_vulnerabilities.set([
        vuln_objs["Missing MFA on contractor accounts"],
    ])
    inc_vendor.realised_risks.set([r_scada])
    inc_vendor.linked_requirements.set([
        iso_reqs["A.5.26"], iso_reqs["A.8.22"],
        nis2_reqs["NIS2-21.d"], nis2_reqs["NIS2-23.1"],
    ])
    inc_vendor.transition_to(
        INCIDENT_STEP_TRIAGED, elise, enforce_permission=False,
    )
    inc_vendor.transition_to(
        INCIDENT_STEP_INVESTIGATING, thomas, enforce_permission=False,
    )

    # --- INCD : the annual exercise --------------------------------------
    # Identical lifecycle, identical gates, excluded from every KPI, and it
    # generates no notification obligation at all (RG-INC-17). Closing it is
    # what writes the A.5.24 plan-testing evidence onto the response plan.
    inc3_start = NOW - timedelta(days=24, hours=9)
    inc_exercise = Incident.declare(
        elise,
        title="Tabletop exercise : ransomware on the corporate file estate",
        summary=(
            "Annual exercise required by the incident response plan. A "
            "simulated ransomware detonation on the corporate file server, run "
            "through the real process, the real stepper and the real "
            "chronology, with the IT, OT, legal and communication teams around "
            "the table."
        ),
        description=(
            "Scenario : at 09:00 the EDR reports mass encryption on the file "
            "server, and the backup console shows the last successful job 26 "
            "hours earlier. The teams were asked to declare, triage, contain, "
            "eradicate, recover and communicate, using the real runbooks and "
            "the real escalation matrix."
        ),
        category=ThreatCategory.RANSOMWARE,
        severity=Criticality.HIGH,
        detection_source=DetectionSource.OTHER,
        tlp=TrafficLightProtocol.GREEN,
        is_exercise=True,
        availability_impact=True,
        integrity_impact=True,
        occurred_at=inc3_start,
        detected_at=inc3_start,
        declared_at=inc3_start + timedelta(minutes=10),
        triaged_at=inc3_start + timedelta(minutes=45),
        contained_at=inc3_start + timedelta(hours=2),
        eradicated_at=inc3_start + timedelta(hours=3, minutes=30),
        recovered_at=inc3_start + timedelta(hours=5),
        closed_at=inc3_start + timedelta(days=1, hours=2),
        response_plan=irp,
        incident_manager=marc,
        reporter=elise,
    )
    inc_exercise.scopes.set([scope_group, scope_it])
    inc_exercise.affected_support_assets.set([sa_backup, sa_laptops, sa_ad])
    inc_exercise.affected_essential_assets.set([ea_billing])
    inc_exercise.affected_sites.set([site_hq])
    inc_exercise.affected_activities.set([act_itsm])
    inc_exercise.threats.set([threat_objs["Ransomware attack"]])
    inc_exercise.realised_risks.set([r_ransomware])
    inc_exercise.linked_requirements.set([
        iso_reqs["A.5.24"], iso_reqs["A.5.26"], iso_reqs["A.5.29"],
    ])
    for step, actor in [
        (INCIDENT_STEP_TRIAGED, elise),
        (INCIDENT_STEP_INVESTIGATING, marc),
        (INCIDENT_STEP_CONTAINED, marc),
        (INCIDENT_STEP_ERADICATED, marc),
        (INCIDENT_STEP_RECOVERED, marc),
        (INCIDENT_STEP_PIR, elise),
    ]:
        inc_exercise.transition_to(step, actor, enforce_permission=False)

    # --- the events that were assessed and NOT promoted ------------------
    # The single most audit-relevant rows in the module : A.5.25 asks to see
    # the events that were decided not to be incidents, and who decided.
    ev_mail = SecurityEvent.report(
        thomas,
        title="Suspicious maintenance e-mail received by a plant technician",
        description=(
            "A technician at the Normandy farm forwarded an e-mail announcing "
            "an emergency firmware update and carrying a link to a download "
            "portal. He did not click it and reported it through the service "
            "desk."
        ),
        event_class=SecurityEventClass.EVENT,
        category=ThreatCategory.SOCIAL_ENGINEERING,
        detection_source=DetectionSource.EMPLOYEE_REPORT,
        source_reference="SD-2026-4402",
        detected_at=NOW - timedelta(days=9, hours=2),
        reported_at=NOW - timedelta(days=9, hours=1, minutes=40),
        reporter=thomas,
    )
    ev_mail.scopes.set([scope_group, scope_ot])
    ev_mail.affected_sites.set([site_wind])
    ev_mail.assessed_at = NOW - timedelta(days=8, hours=20)
    ev_mail.assessed_by = elise
    ev_mail.transition_to(
        EVENT_STEP_UNDER_ASSESSMENT, elise, enforce_permission=False,
    )
    ev_mail.transition_to(
        EVENT_STEP_DISCARDED, elise, enforce_permission=False,
        comment=(
            "Assessed with the SOC : the message is a genuine TurbinTech "
            "maintenance notice. The sending domain, the DKIM signature and "
            "the contact named in the contract all match, and the link "
            "resolves to the vendor's documented portal. Confirmed by "
            "telephone with the vendor's account team the same morning. No "
            "action required. Recorded so the decision, and the person who "
            "took it, are evidenced (A.5.25)."
        ),
    )

    ev_weakness = SecurityEvent.report(
        julien,
        title="Default administrative credentials on the legacy metering gateway",
        description=(
            "The annual penetration test found the vendor's default "
            "administrative account still enabled on the metering gateway at "
            "the hydro station, reachable from the plant network. Not "
            "exploited beyond proving the login works."
        ),
        event_class=SecurityEventClass.WEAKNESS,
        category=ThreatCategory.UNAUTHORIZED_ACCESS,
        detection_source=DetectionSource.PENETRATION_TEST,
        source_reference="PT-2026-02, finding 4",
        detected_at=NOW - timedelta(days=17, hours=5),
        reported_at=NOW - timedelta(days=17, hours=4),
        reporter=julien,
    )
    ev_weakness.scopes.set([scope_group, scope_ot])
    ev_weakness.affected_support_assets.set([sa_metering])
    ev_weakness.affected_sites.set([site_hydro])
    ev_weakness.assessed_at = NOW - timedelta(days=16, hours=6)
    ev_weakness.assessed_by = julien
    ev_weakness.transition_to(
        EVENT_STEP_UNDER_ASSESSMENT, julien, enforce_permission=False,
    )
    ev_weakness.assessment_notes = (
        "Reproduced by the OT team on the gateway itself. Nothing was "
        "exploited, no session other than the tester's appears in the device "
        "log, so this is a weakness and not an incident : it belongs in the "
        "vulnerability register, where the replacement project already tracks "
        "the device."
    )
    ev_weakness.save()
    ev_weakness.promote_to_vulnerability(
        julien,
        "Recorded as a weakness : default credentials still enabled, not "
        "exploited. Tracked in the vulnerability register against the metering "
        "gateway replacement.",
        enforce_permission=False,
        category="weak_authentication",
        severity="high",
        remediation_guidance=(
            "Disable the vendor default account, set a unique credential from "
            "the vault, and restrict the management interface to the "
            "engineering VLAN until the gateway is replaced."
        ),
    )

    # The anonymous channel A.6.8 requires : no reporter, no reporter label,
    # enforced by a database constraint. Still under assessment, so the triage
    # queue on the dashboard is not empty.
    ev_anon = SecurityEvent.report(
        elise,
        title="Shared administrator password circulating in a team chat",
        description=(
            "Anonymous report : an administrator password for a production "
            "server is said to be pasted in a team chat channel that several "
            "contractors can read."
        ),
        event_class=SecurityEventClass.WEAKNESS,
        category=ThreatCategory.UNAUTHORIZED_ACCESS,
        detection_source=DetectionSource.EMPLOYEE_REPORT,
        detected_at=NOW - timedelta(days=2, hours=6),
        reported_at=NOW - timedelta(days=2, hours=5),
        is_anonymous=True,
    )
    ev_anon.scopes.set([scope_group, scope_it])
    ev_anon.affected_support_assets.set([sa_collab, sa_ad])
    ev_anon.assessed_at = NOW - timedelta(days=1, hours=20)
    ev_anon.assessed_by = marc
    ev_anon.transition_to(
        EVENT_STEP_UNDER_ASSESSMENT, marc, enforce_permission=False,
    )
    ev_anon.assessment_notes = (
        "The named account exists and its password age matches the report. "
        "The channel history is being retrieved with the works council "
        "informed, so no verdict yet."
    )
    ev_anon.save()

    # ------------------------------------- response, evidence, obligations
    _phase("Response actions, evidence and regulatory obligations...")

    # --- response actions -------------------------------------------------
    act_disable = IncidentResponseAction.objects.create(
        incident=inc_portal, action_type=ResponseActionType.CONTAINMENT,
        title="Disable the invoice download endpoint",
        description=(
            "Switch the feature flag off at the CDN so no invoice can be "
            "downloaded while the fix is prepared."
        ),
        owner=marc, due_at=inc1_awareness + timedelta(hours=1),
        started_at=inc1_awareness + timedelta(minutes=20),
    )
    act_disable.mark_done(
        marc,
        outcome=(
            "Endpoint returning 503 from 09:12. Verified from two customer "
            "accounts that no invoice can be downloaded."
        ),
        completed_at=inc1_awareness + timedelta(minutes=45),
    )
    act_logs = IncidentResponseAction.objects.create(
        incident=inc_portal, action_type=ResponseActionType.EVIDENCE_COLLECTION,
        title="Extract the portal access logs before they rotate",
        description=(
            "Fourteen days of application access logs, exported read-only from "
            "the log platform, hashed at acquisition."
        ),
        owner=marc, performed_by=marc,
        due_at=inc1_awareness + timedelta(hours=3),
        started_at=inc1_awareness + timedelta(hours=1),
    )
    act_logs.mark_done(
        marc,
        outcome=(
            "14 days exported and sealed. The extract is what established that "
            "15 invoices were opened across accounts, by 3 customers."
        ),
        completed_at=inc1_awareness + timedelta(hours=2, minutes=10),
    )
    act_patch = IncidentResponseAction.objects.create(
        incident=inc_portal, action_type=ResponseActionType.ERADICATION,
        title="Deploy the ownership check on the invoice endpoint",
        description=(
            "Restore the contract ownership assertion removed in 4.12.1 and "
            "ship it as 4.12.2."
        ),
        owner=marc, due_at=inc1_awareness + timedelta(hours=8),
        started_at=inc1_awareness + timedelta(hours=2),
    )
    act_patch.mark_done(
        marc,
        outcome=(
            "4.12.2 deployed at 14:05 and the endpoint re-enabled after the "
            "authorisation test suite passed on production data."
        ),
        completed_at=inc1_awareness + timedelta(hours=5),
    )
    act_notice = IncidentResponseAction.objects.create(
        incident=inc_portal, action_type=ResponseActionType.COMMUNICATION,
        title="Write and send the customer notice",
        description=(
            "Art. 34 communication to the 1 214 customers whose invoices were "
            "exposed, plus a call to the 3 who reported it."
        ),
        owner=ines, due_at=inc1_awareness + timedelta(days=1, hours=12),
        started_at=inc1_awareness + timedelta(hours=6),
    )
    act_notice.mark_done(
        ines,
        outcome=(
            "E-mail sent to 1 214 customers and a notice published in the "
            "portal. 37 replies handled by the support team, 2 escalated to "
            "the DPO."
        ),
        completed_at=inc1_awareness + timedelta(days=1, hours=4),
    )
    IncidentResponseAction.objects.create(
        incident=inc_portal, action_type=ResponseActionType.ERADICATION,
        title="Rotate the invoicing service API keys",
        description="Precautionary rotation of the service-to-service keys.",
        status=ResponseActionStatus.CANCELLED,
        owner=marc, due_at=inc1_awareness + timedelta(days=1),
        outcome=(
            "Cancelled at the review : the defect was a missing authorisation "
            "check, no credential was exposed and rotation would have added an "
            "outage for nothing."
        ),
    )

    act_tunnel = IncidentResponseAction.objects.create(
        incident=inc_vendor, action_type=ResponseActionType.CONTAINMENT,
        title="Close the vendor maintenance tunnel at the perimeter",
        owner=marc, due_at=inc2_detected + timedelta(hours=1),
        started_at=inc2_detected + timedelta(minutes=50),
    )
    act_tunnel.mark_done(
        marc,
        outcome=(
            "Tunnel down at 21:40 and the contractor account disabled. The "
            "vendor was told by telephone before the cut."
        ),
        completed_at=inc2_detected + timedelta(hours=1, minutes=10),
    )
    act_isolate = IncidentResponseAction.objects.create(
        incident=inc_vendor, action_type=ResponseActionType.CONTAINMENT,
        title="Isolate the vendor VLAN from the control room network",
        owner=thomas, due_at=inc2_detected + timedelta(hours=2),
        started_at=inc2_detected + timedelta(hours=1, minutes=15),
    )
    act_isolate.mark_done(
        thomas,
        outcome=(
            "VLAN 412 isolated at the plant firewall. Remote supervision lost "
            "for nine hours and twenty minutes, local control kept throughout."
        ),
        completed_at=inc2_detected + timedelta(hours=2),
    )
    act_image = IncidentResponseAction.objects.create(
        incident=inc_vendor, action_type=ResponseActionType.EVIDENCE_COLLECTION,
        title="Image the jump host memory before rebooting it",
        owner=marc, performed_by=marc,
        due_at=inc2_detected + timedelta(hours=4),
        started_at=inc2_detected + timedelta(hours=2, minutes=30),
    )
    act_image.mark_done(
        marc,
        outcome=(
            "Memory image acquired with the SOC's acquisition tool, hashed and "
            "sealed before the host was rebooted."
        ),
        completed_at=inc2_detected + timedelta(hours=3, minutes=20),
    )
    IncidentResponseAction.objects.create(
        incident=inc_vendor, action_type=ResponseActionType.ESCALATION,
        title="Get the vendor's session logs for the two unscheduled sessions",
        description=(
            "Formal request to TurbinTech for the full session recordings and "
            "the source addresses."
        ),
        status=ResponseActionStatus.BLOCKED,
        owner=elise, due_at=NOW - timedelta(hours=10),
        started_at=inc2_detected + timedelta(hours=6),
        outcome="",
    )
    IncidentResponseAction.objects.create(
        incident=inc_vendor, action_type=ResponseActionType.RECOVERY,
        title="Reopen vendor maintenance through the jump host with MFA",
        description=(
            "No vendor session is reopened until the account is enrolled in "
            "MFA and every session is recorded."
        ),
        status=ResponseActionStatus.PLANNED,
        owner=thomas, due_at=NOW + timedelta(days=2),
    )

    ex_isolate = IncidentResponseAction.objects.create(
        incident=inc_exercise, action_type=ResponseActionType.CONTAINMENT,
        title="Isolate the simulated infected file server",
        owner=marc, due_at=inc3_start + timedelta(hours=1),
        started_at=inc3_start + timedelta(minutes=20),
    )
    ex_isolate.mark_done(
        marc,
        outcome=(
            "Isolation walked through on the real console up to the last "
            "confirmation, which was not sent. Took 22 minutes against the 15 "
            "assumed by the runbook."
        ),
        completed_at=inc3_start + timedelta(hours=1, minutes=52),
    )
    ex_restore = IncidentResponseAction.objects.create(
        incident=inc_exercise, action_type=ResponseActionType.RECOVERY,
        title="Restore the file share from the immutable vault",
        owner=marc, due_at=inc3_start + timedelta(hours=4),
        started_at=inc3_start + timedelta(hours=2, minutes=30),
    )
    ex_restore.mark_done(
        marc,
        outcome=(
            "Restore procedure walked through on paper. Nobody in the room "
            "could state the recovery time objective of the file share, and "
            "the runbook does not carry it. Raised as a finding."
        ),
        completed_at=inc3_start + timedelta(hours=4, minutes=10),
    )
    ex_comms = IncidentResponseAction.objects.create(
        incident=inc_exercise, action_type=ResponseActionType.COMMUNICATION,
        title="Run the crisis communication drill with the Executive Committee",
        owner=elise, performed_by=ines,
        due_at=inc3_start + timedelta(hours=5),
        started_at=inc3_start + timedelta(hours=4, minutes=15),
    )
    ex_comms.mark_done(
        ines,
        outcome=(
            "Holding statement drafted in 25 minutes and approved by the CIO. "
            "The customer-facing wording had to be rewritten twice for want of "
            "a pre-approved template."
        ),
        completed_at=inc3_start + timedelta(hours=5, minutes=10),
    )

    # --- evidence and its chain of custody --------------------------------
    # One item Cairn holds inline, hashed and verified for real, and three
    # registered by reference : the platform holds the fingerprint, not the
    # artefact, which is how a disk image or a physical device is registered.
    # The exposure window : from the faulty release to the fix. Everything the
    # file says about dates is derived from it, so the dataset never goes stale.
    exposure_from = inc_portal.occurred_at
    exposure_to = inc1_awareness + timedelta(hours=5)
    portal_log_index = f"portal-app-{exposure_from:%Y-%m}"
    portal_log_name = (
        f"portal-app-access-{exposure_from:%Y-%m-%d}_{exposure_to:%Y-%m-%d}.log"
    )
    portal_log_bytes = (
        "# Voltara customer portal - application access log extract\n"
        f"# window {exposure_from:%Y-%m-%dT00:00:00Z} .. "
        f"{exposure_to:%Y-%m-%dT00:00:00Z} (UTC)\n"
        "# exported read-only from the log platform, job 88214\n"
        f"{exposure_from + timedelta(days=7):%Y-%m-%d}T08:41:07Z contract=4471-88 "
        "GET /api/invoices/INV-118342.pdf owner=5120-03 status=200\n"
        f"{exposure_from + timedelta(days=7):%Y-%m-%d}T08:44:52Z contract=4471-88 "
        "GET /api/invoices/INV-118345.pdf owner=5120-03 status=200\n"
        f"{exposure_from + timedelta(days=8):%Y-%m-%d}T19:02:11Z contract=5120-03 "
        "GET /api/invoices/INV-117902.pdf owner=4471-88 status=200\n"
        f"{exposure_from + timedelta(days=12):%Y-%m-%d}T11:27:40Z contract=6633-21 "
        "GET /api/invoices/INV-118990.pdf owner=4471-88 status=200\n"
        "# 15 cross-account reads in total, 3 distinct contracts, no bulk pattern\n"
    ).encode("utf-8")
    portal_log_digest = hashlib.sha256(portal_log_bytes).hexdigest()

    evid_logs = IncidentEvidence(
        incident=inc_portal,
        title="Customer portal access logs, 14-day window",
        description=(
            "The extract that establishes which invoices were opened across "
            "accounts, by whom and when. Quoted in the CNIL notification."
        ),
        evidence_type=EvidenceType.LOG_EXTRACT,
        collected_at=inc1_awareness + timedelta(hours=2),
        collected_by=marc,
        collection_method=(
            "Read-only export from the log platform (job 88214) against the "
            "immutable index, run by the platform owner with the incident "
            "manager watching. SHA-256 computed on the exported file before it "
            "left the platform and compared after transfer."
        ),
        source_support_asset=sa_portal,
        source_description=f"Log platform, index {portal_log_index}",
        storage_location="Cairn evidence store, copy in the Roubaix evidence safe",
        original_filename=portal_log_name,
        file_size=len(portal_log_bytes),
        content_hash=portal_log_digest,
        hash_algorithm=HashAlgorithm.SHA256,
        tlp=TrafficLightProtocol.AMBER,
        legal_hold=True,
        retention_until=years_ahead(5),
        admissibility_notes=(
            "Counsel advised holding the extract for five years : two "
            "customers have raised the possibility of a claim. Chain of "
            "custody form CC-2026-018 countersigned by the forensics provider."
        ),
        created_by=marc,
    )
    evid_logs.file = ContentFile(portal_log_bytes, name=portal_log_name)
    evid_logs.sealed_at = inc1_awareness + timedelta(hours=2, minutes=30)
    evid_logs.save()
    evid_logs.transition_to(
        EVIDENCE_STEP_COLLECTED, marc, enforce_permission=False,
    )
    evid_logs.transition_to(
        EVIDENCE_STEP_SECURED, marc, enforce_permission=False,
        comment="Hash recomputed after transfer and matched. Item sealed.",
    )
    # Handed to the forensics provider and returned. A bailiff, a laboratory or
    # a data subject's counsel is not a supplier, which is why the counterparty
    # is recorded as free text rather than as a supplier row.
    EvidenceCustodyEvent.objects.create(
        evidence=evid_logs, action=CustodyAction.TRANSFERRED,
        occurred_at=timezone.now(), actor=marc,
        counterparty="Nina Kaufmann",
        counterparty_organisation="Helvetia Digital Forensics",
        location="Roubaix evidence safe, sealed bag EB-2026-0041",
        hash_at_event=portal_log_digest,
        notes=(
            "Handed over for independent analysis of the cross-account reads. "
            "Bag sealed and signed by both parties; the receiving analyst "
            "recomputed the digest before signing."
        ),
    )
    EvidenceCustodyEvent.objects.create(
        evidence=evid_logs, action=CustodyAction.RETURNED,
        occurred_at=timezone.now(), actor=marc,
        counterparty="Nina Kaufmann",
        counterparty_organisation="Helvetia Digital Forensics",
        location="Roubaix evidence safe, sealed bag EB-2026-0041",
        hash_at_event=portal_log_digest,
        notes=(
            "Returned with the analysis report, seal intact, digest matched at "
            "the handover."
        ),
    )
    evid_logs.transition_to(
        EVIDENCE_STEP_ANALYSED, marc, enforce_permission=False,
        comment=(
            "Provider report received : 15 cross-account reads, 3 distinct "
            "contracts, no enumeration and no bulk download."
        ),
    )
    # A real re-measurement of the stored artefact, which appends its own
    # ledger row and stamps the verification verdict.
    evid_logs.verify_integrity(
        elise,
        notes="Verification run at the close of the incident file.",
    )
    evid_logs.transition_to(
        EVIDENCE_STEP_RETAINED, elise, enforce_permission=False,
    )

    evid_records_name = f"affected-invoice-records-{exposure_to:%Y-%m-%d}.csv"
    evid_records_digest = hashlib.sha256(
        f"voltara/incident/portal/{evid_records_name}".encode("utf-8")
    ).hexdigest()
    evid_records = IncidentEvidence(
        incident=inc_portal,
        title="Export of the 1 842 exposed invoice records",
        description=(
            "The list of invoices reachable across accounts, used to build the "
            "notification perimeter."
        ),
        evidence_type=EvidenceType.DATABASE_EXPORT,
        collected_at=inc1_awareness + timedelta(hours=6),
        collected_by=ines,
        collection_method=(
            "SELECT run by the DBA on the read replica with the query text "
            "recorded, exported to CSV and hashed on the jump host. The "
            "platform holds the fingerprint; the file itself stays in the "
            "restricted share because it carries customer data."
        ),
        source_description="Billing database, read replica bill-ro-02",
        storage_location=(
            "Restricted share \\\\voltara\\ir\\INCD-portal\\, retention folder"
        ),
        original_filename=evid_records_name,
        file_size=412_889,
        content_hash=evid_records_digest,
        hash_algorithm=HashAlgorithm.SHA256,
        tlp=TrafficLightProtocol.RED,
        retention_until=years_ahead(3),
        admissibility_notes=(
            "Holds personal data : access limited to the DPO, the incident "
            "manager and counsel."
        ),
        created_by=ines,
    )
    evid_records.sealed_at = inc1_awareness + timedelta(hours=6, minutes=20)
    evid_records.save()
    evid_records.transition_to(
        EVIDENCE_STEP_COLLECTED, ines, enforce_permission=False,
    )
    evid_records.transition_to(
        EVIDENCE_STEP_SECURED, ines, enforce_permission=False,
    )
    evid_records.transition_to(
        EVIDENCE_STEP_RETAINED, amelia, enforce_permission=False,
    )

    evid_receipt_digest = hashlib.sha256(
        b"voltara/incident/portal/cnil-notification-receipt-NOT-2026-118342.pdf"
    ).hexdigest()
    evid_receipt = IncidentEvidence(
        incident=inc_portal,
        title="CNIL notification receipt",
        description=(
            "The receipt returned by the CNIL portal, kept as the proof that "
            "the Art. 33(1) filing was made and when."
        ),
        evidence_type=EvidenceType.DOCUMENT,
        collected_at=inc1_awareness + timedelta(hours=96, minutes=15),
        collected_by=amelia,
        collection_method=(
            "PDF downloaded from the CNIL portal immediately after submission "
            "and hashed on the DPO's workstation."
        ),
        source_description="CNIL online notification portal",
        storage_location="Cairn evidence store, DPO records folder",
        original_filename="cnil-receipt-NOT-2026-118342.pdf",
        file_size=88_431,
        content_hash=evid_receipt_digest,
        hash_algorithm=HashAlgorithm.SHA256,
        tlp=TrafficLightProtocol.AMBER,
        retention_until=years_ahead(5),
        created_by=amelia,
    )
    evid_receipt.sealed_at = inc1_awareness + timedelta(hours=96, minutes=30)
    evid_receipt.save()
    evid_receipt.transition_to(
        EVIDENCE_STEP_COLLECTED, amelia, enforce_permission=False,
    )
    evid_receipt.transition_to(
        EVIDENCE_STEP_SECURED, amelia, enforce_permission=False,
    )
    evid_receipt.transition_to(
        EVIDENCE_STEP_RETAINED, amelia, enforce_permission=False,
    )

    evid_memory_digest = hashlib.sha256(
        b"voltara/incident/vendor/jump-host-ot-01-memory-2026.mem"
    ).hexdigest()
    evid_memory = IncidentEvidence(
        incident=inc_vendor,
        title="Memory image of the OT jump host",
        description=(
            "Acquired before the reboot, because the vendor sessions left no "
            "artefact on disk."
        ),
        evidence_type=EvidenceType.MEMORY_DUMP,
        collected_at=inc2_detected + timedelta(hours=3),
        collected_by=marc,
        collection_method=(
            "Live acquisition with the SOC's acquisition tool over a "
            "write-blocked USB device, host left powered until the image was "
            "hashed. Witnessed by the OT manager."
        ),
        source_support_asset=sa_vpn,
        source_description="Jump host OT-JMP-01, Normandy control room",
        storage_location=(
            "SentinelWatch forensic vault, case SW-IR-2026-118, plus a copy in "
            "the Roubaix evidence safe"
        ),
        original_filename="ot-jmp-01-memory.mem",
        file_size=17_179_869_184,
        content_hash=evid_memory_digest,
        hash_algorithm=HashAlgorithm.SHA512,
        tlp=TrafficLightProtocol.RED,
        legal_hold=True,
        admissibility_notes=(
            "A complaint to the public prosecutor is being prepared, so the "
            "image is under legal hold and carries no retention date : nothing "
            "is destroyed while the hold stands."
        ),
        created_by=marc,
    )
    evid_memory.sealed_at = inc2_detected + timedelta(hours=3, minutes=40)
    evid_memory.save()
    evid_memory.transition_to(
        EVIDENCE_STEP_COLLECTED, marc, enforce_permission=False,
    )
    evid_memory.transition_to(
        EVIDENCE_STEP_SECURED, marc, enforce_permission=False,
        comment="Digest recorded on the acquisition form and in the SOC case.",
    )
    EvidenceCustodyEvent.objects.create(
        evidence=evid_memory, action=CustodyAction.COPIED,
        occurred_at=timezone.now(), actor=marc,
        location="SentinelWatch forensic vault, case SW-IR-2026-118",
        hash_at_event=evid_memory_digest,
        notes=(
            "Working copy taken for analysis; the sealed original stays in the "
            "safe."
        ),
    )
    evid_memory.transition_to(
        EVIDENCE_STEP_ANALYSED, marc, enforce_permission=False,
        comment=(
            "Analysis under way at the SOC : the two vendor sessions are being "
            "reconstructed from the network stack."
        ),
    )

    # --- the GDPR qualification -------------------------------------------
    # Opened by the triage transition because the personal-data flag is set;
    # it is never closed by clearing that flag, only by a named person taking
    # a decision on the record.
    breach = inc_portal.personal_data_breach
    breach.controller_role = ControllerRole.CONTROLLER
    breach.lead_authority = auth_cnil
    breach.cross_border_eu = False
    breach.nature = (
        "Unauthorised disclosure of invoices between customer accounts through "
        "a missing ownership check on the portal's invoice download endpoint. "
        "A confidentiality breach only : no data was altered and none was lost."
    )
    breach.data_categories = ["identity", "contact", "billing", "consumption"]
    breach.special_categories = False
    breach.data_subject_categories = ["Residential customers", "Small business customers"]
    breach.approximate_data_subjects = 1214
    breach.approximate_records = 1842
    breach.volume_is_estimate = False
    breach.dpo_contact = "Amelia Rossi, Data Protection Officer, dpo@voltara.example"
    breach.likely_consequences = (
        "The exposed invoices carry name, postal address, contract reference "
        "and monthly consumption. The realistic harm is targeted fraud using a "
        "plausible energy invoice, and inference about occupancy from the "
        "consumption curve. No payment data, no credentials and no special "
        "category data is involved."
    )
    breach.measures_taken = (
        "Endpoint disabled within 45 minutes of qualification and patched "
        "within 5 hours; access logs preserved and analysed to bound the "
        "exposure to 15 actual reads; the 1 214 customers whose invoices were "
        "reachable were informed individually; authorisation tests added to "
        "the release pipeline as a corrective action."
    )
    breach.high_risk_to_rights = True
    breach.high_risk_justification = (
        "The DPO concluded a high risk under Art. 34(1) : the combination of "
        "identity, address and consumption supports convincing fraud against "
        "residential customers, and the exposure was open to any authenticated "
        "customer for fourteen days."
    )
    breach.article_34_exemption = Art34Ground.NONE
    breach.register_entry_reference = f"REG-VIOL-{TODAY.year}-03"
    breach.qualified_by = amelia
    breach.qualified_at = inc1_awareness + timedelta(hours=3)
    breach.save()
    breach.transition_to(
        BREACH_STEP_CONFIRMED, amelia, enforce_permission=False,
        comment=(
            "Confirmed as a personal data breach : unauthorised disclosure of "
            "customer invoices, 1 214 data subjects, high risk to rights and "
            "freedoms recorded, no Art. 34(3) exemption relied on."
        ),
    )
    breach.transition_to(
        BREACH_STEP_DOCUMENTED, amelia, enforce_permission=False,
    )

    # --- the obligation register ------------------------------------------
    # Four obligations were instantiated at triage from the plan and the
    # catalogue, and confirming the breach added the Art. 34 duty. Two are
    # filed, one late, and two are decided not required with a named decider
    # and a written rationale.
    o_cnil = obligation_for(inc_portal, NotificationRegime.GDPR_ART33_AUTHORITY)
    o_cnil.decided_by = amelia
    o_cnil.decided_at = inc1_awareness + timedelta(hours=3, minutes=30)
    o_cnil.transition_to(
        NOTIFICATION_STEP_REQUIRED, amelia, enforce_permission=False,
        comment=(
            "Required : a confirmed breach of personal data affecting 1 214 "
            "data subjects, with no ground to consider it unlikely to result "
            "in a risk."
        ),
    )
    o_cnil.recipient_name = "CNIL, service des violations de donnees"
    o_cnil.channel = NotificationChannel.PORTAL
    o_cnil.content = (
        "Notification under Art. 33(1).\n\n"
        "Nature : unauthorised disclosure of customer invoices between "
        "accounts, caused by a missing ownership check on the portal's invoice "
        "download endpoint shipped in release 4.12.1.\n"
        "Categories of data : identity, postal address, contract reference, "
        "monthly consumption. No payment data, no credentials, no special "
        "category data.\n"
        "Scale : 1 842 invoices belonging to 1 214 data subjects were "
        "reachable; the access logs show 15 were actually opened, by 3 "
        "customers, all of whom reported it.\n"
        "DPO contact : Amelia Rossi, dpo@voltara.example.\n"
        "Likely consequences : targeted fraud using a plausible energy "
        "invoice, and inference about occupancy from the consumption curve.\n"
        "Measures : endpoint disabled 45 minutes after qualification, fix "
        "deployed within 5 hours, logs preserved and analysed, affected "
        "customers informed individually under Art. 34, authorisation tests "
        "added to the release pipeline.\n"
        "The notification is filed 24 hours beyond the 72-hour limit : the "
        "log analysis needed to state the scale was completed on the evening "
        "of the third day and the filing was made the following morning. The "
        "delay is stated to the authority in these terms."
    )
    o_cnil.proof_filename = "cnil-receipt-NOT-2026-118342.pdf"
    o_cnil.proof_file_content = (
        b"%PDF-1.4\n% CNIL notification receipt NOT-2026-118342 (demo).\n%%EOF\n"
    )
    o_cnil.proof_evidence = evid_receipt
    o_cnil.save()
    o_cnil.transition_to(
        NOTIFICATION_STEP_DRAFTED, amelia, enforce_permission=False,
    )
    filing_cnil = o_cnil.record_filing(
        amelia,
        submitted_at=inc1_awareness + timedelta(hours=96),
        channel=NotificationChannel.PORTAL,
        subject="Notification de violation de donnees a caractere personnel",
        content=o_cnil.content,
        recipient_name="CNIL, service des violations de donnees",
        external_reference="NOT-2026-118342",
        proof_file_content=o_cnil.proof_file_content,
        proof_filename=o_cnil.proof_filename,
        comment=(
            "Filed on the portal 24 hours past the limit; the reason for the "
            "delay is stated in the notification itself."
        ),
    )
    filing_cnil.record_outcome(
        outcome=FilingOutcome.ACKNOWLEDGED,
        acknowledged_at=inc1_awareness + timedelta(hours=97),
        external_reference="NOT-2026-118342",
    )
    o_cnil.acknowledgement_reference = "NOT-2026-118342"
    o_cnil.acknowledged_at = inc1_awareness + timedelta(hours=97)
    o_cnil.save()
    o_cnil.transition_to(
        NOTIFICATION_STEP_ACKNOWLEDGED, amelia, enforce_permission=False,
    )
    # Art. 33(4) phased provision : an amendment is a further filing, never a
    # rewrite of what was already sent.
    o_cnil.record_filing(
        amelia,
        submitted_at=NOW - timedelta(days=1, hours=2),
        channel=NotificationChannel.PORTAL,
        subject="Complement Art. 33(4) - resultat de l'analyse des journaux",
        content=(
            "Complement filed under Art. 33(4). The forensic analysis of the "
            "access logs is complete : 15 cross-account reads, 3 distinct "
            "contracts, no enumeration and no bulk download. The perimeter "
            "notified on the initial filing is unchanged."
        ),
        recipient_name="CNIL, service des violations de donnees",
        external_reference="NOT-2026-118342",
        is_correction=True,
        supersedes=filing_cnil,
    )

    o_subjects = obligation_for(
        inc_portal, NotificationRegime.GDPR_ART34_DATA_SUBJECT
    )
    o_subjects.decided_by = amelia
    o_subjects.decided_at = inc1_awareness + timedelta(hours=4)
    o_subjects.transition_to(
        NOTIFICATION_STEP_REQUIRED, amelia, enforce_permission=False,
        comment=(
            "Required : a high risk to the rights and freedoms of the data "
            "subjects is recorded, and no Art. 34(3) exemption is relied on. "
            "The data was not encrypted at rest for the reader, the risk has "
            "not ceased, and 1 214 individual e-mails are not a "
            "disproportionate effort."
        ),
    )
    o_subjects.recipient_name = "1 214 affected customers"
    o_subjects.recipient_stakeholder = sh_customers
    o_subjects.channel = NotificationChannel.EMAIL
    o_subjects.content = (
        "Dear customer,\n\n"
        f"Between {exposure_from:%d %B} and {exposure_to:%d %B}, a defect in "
        "our customer portal made it "
        "possible for a signed-in customer to open an invoice belonging to "
        "another customer. One or more of your invoices was reachable in this "
        "way. The invoice carries your name, your postal address, your "
        "contract reference and your monthly consumption. It carries no bank "
        "details, no payment card and no password.\n\n"
        f"The defect was corrected on {exposure_to:%d %B}. Our analysis of the "
        "access logs "
        "shows that fifteen invoices were actually opened; we are contacting "
        "the customers concerned individually.\n\n"
        "We advise you to treat with caution any message referring to your "
        "energy invoices and asking for a payment or a bank detail. Voltara "
        "will never ask for your bank details by e-mail.\n\n"
        "Our Data Protection Officer is reachable at dpo@voltara.example. You "
        "may also lodge a complaint with the CNIL."
    )
    o_subjects.save()
    o_subjects.transition_to(
        NOTIFICATION_STEP_DRAFTED, ines, enforce_permission=False,
    )
    o_subjects.record_filing(
        ines,
        submitted_at=inc1_awareness + timedelta(days=1, hours=4),
        channel=NotificationChannel.EMAIL,
        subject="Information importante concernant vos factures",
        content=o_subjects.content,
        recipient_name="1 214 affected customers",
        external_reference=f"CAMP-{exposure_to:%Y-%m%d}",
        comment=(
            "Sent to 1 214 addresses, 6 hard bounces handled by post, and a "
            "notice published in the portal for signed-in customers."
        ),
    )

    o_ew = obligation_for(inc_portal, NotificationRegime.NIS2_EARLY_WARNING)
    o_ew.decided_by = elise
    o_ew.decided_at = inc1_awareness + timedelta(hours=3)
    o_ew.transition_to(
        NOTIFICATION_STEP_NOT_REQUIRED, elise, enforce_permission=False,
        comment=(
            "Not required : the incident is not significant within the meaning "
            "of NIS2 Art. 23(3). It affected the customer self-service portal "
            "only, with no effect on the supply, the dispatch or the metering "
            "of energy, and none of the thresholds of the implementing act is "
            "met. The significance determination is recorded on the incident, "
            "with its reasoning, and the CISO took this decision on the same "
            "morning."
        ),
    )
    o_notif = obligation_for(inc_portal, NotificationRegime.NIS2_NOTIFICATION)
    o_notif.decided_by = elise
    o_notif.decided_at = inc1_awareness + timedelta(hours=3)
    o_notif.transition_to(
        NOTIFICATION_STEP_NOT_REQUIRED, elise, enforce_permission=False,
        comment=(
            "Not required, for the same reason as the early warning : no "
            "significant incident, so no NIS2 notification duty arises. The "
            "obligation is kept in the register with its decision rather than "
            "deleted, because deleting it would destroy the evidence that the "
            "regime was considered at all."
        ),
    )
    o_customers = obligation_for(
        inc_portal, NotificationRegime.CONTRACTUAL_CUSTOMER
    )
    o_customers.decided_by = ines
    o_customers.decided_at = inc1_awareness + timedelta(hours=5)
    o_customers.transition_to(
        NOTIFICATION_STEP_REQUIRED, ines, enforce_permission=False,
        comment=(
            "Required : the framework agreements with the twelve business "
            "customers carry a 72-hour security incident clause, and four of "
            "them hold contracts whose invoices were in the exposed set."
        ),
    )
    o_customers.recipient_name = "Business customers under a framework agreement"
    o_customers.recipient_stakeholder = sh_customers
    o_customers.channel = NotificationChannel.EMAIL
    o_customers.content = (
        "Contractual notice sent to the four business customers whose "
        "invoices were in the exposed set, describing the defect, the exposure "
        "window, the corrective action and the notification made to the CNIL, "
        "as required by the security incident clause of the framework "
        "agreement."
    )
    o_customers.save()
    o_customers.transition_to(
        NOTIFICATION_STEP_DRAFTED, ines, enforce_permission=False,
    )
    o_customers.record_filing(
        ines,
        submitted_at=inc1_awareness + timedelta(days=1, hours=6),
        channel=NotificationChannel.EMAIL,
        subject="Notification contractuelle d'incident de securite",
        content=o_customers.content,
        recipient_name="Business customers under a framework agreement",
        external_reference="CTR-NOTIF-2026-014",
    )

    # The live NIS2 file : the 24-hour early warning is filed and acknowledged,
    # the 72-hour notification is filed and has drawn a request for further
    # information, and the one-month final report's clock only started when the
    # notification was filed.
    o2_ew = obligation_for(inc_vendor, NotificationRegime.NIS2_EARLY_WARNING)
    o2_ew.decided_by = elise
    o2_ew.decided_at = inc2_detected + timedelta(hours=1, minutes=45)
    o2_ew.transition_to(
        NOTIFICATION_STEP_REQUIRED, elise, enforce_permission=False,
        comment=(
            "Required : significant incident, unauthorised access to the "
            "supervision network of a grid-connected farm."
        ),
    )
    o2_ew.channel = NotificationChannel.PORTAL
    o2_ew.content = (
        "Early warning under NIS2 Art. 23(4)(a).\n\n"
        "The incident is suspected of being caused by an unlawful or malicious "
        "act : valid credentials of our turbine vendor's remote maintenance "
        "platform were used outside every scheduled maintenance window, from "
        "an address the vendor does not recognise, followed by scanning of the "
        "control room subnet.\n\n"
        "It may have a cross-border impact : the vendor operates the same "
        "platform for wind farms in Germany and Denmark and has notified those "
        "customers."
    )
    o2_ew.save()
    o2_ew.transition_to(
        NOTIFICATION_STEP_DRAFTED, elise, enforce_permission=False,
    )
    filing_ew = o2_ew.record_filing(
        elise,
        submitted_at=inc2_detected + timedelta(hours=18),
        channel=NotificationChannel.PORTAL,
        subject="Alerte precoce NIS2 - acces non autorise sur le reseau de supervision",
        content=o2_ew.content,
        recipient_name="ANSSI, guichet unique NIS2",
    )
    filing_ew.record_outcome(
        outcome=FilingOutcome.ACKNOWLEDGED,
        acknowledged_at=inc2_detected + timedelta(hours=20),
        external_reference="ANSSI-INC-2026-0412",
    )
    o2_ew.acknowledgement_reference = "ANSSI-INC-2026-0412"
    o2_ew.acknowledged_at = inc2_detected + timedelta(hours=20)
    o2_ew.save()
    o2_ew.transition_to(
        NOTIFICATION_STEP_ACKNOWLEDGED, elise, enforce_permission=False,
    )

    o2_notif = obligation_for(inc_vendor, NotificationRegime.NIS2_NOTIFICATION)
    o2_notif.decided_by = elise
    o2_notif.decided_at = inc2_detected + timedelta(hours=20)
    o2_notif.transition_to(
        NOTIFICATION_STEP_REQUIRED, elise, enforce_permission=False,
        comment="Required : follows the early warning on the same case.",
    )
    o2_notif.channel = NotificationChannel.PORTAL
    o2_notif.content = (
        "Notification under NIS2 Art. 23(4)(b), case ANSSI-INC-2026-0412.\n\n"
        "Initial assessment : two unscheduled sessions opened from the "
        "vendor's compromised maintenance platform towards the Normandy "
        "control room, using a contractor account without multi-factor "
        "authentication. The tunnel was closed and the vendor VLAN isolated "
        "within two hours, at the cost of nine hours and twenty minutes of "
        "remote supervision. Local control was never lost and no setpoint was "
        "modified.\n\n"
        "Severity : critical for the supervision perimeter, no effect on "
        "energy supply.\n\n"
        "Indicators of compromise : source address and session identifiers "
        "communicated by the vendor's CSIRT, attached to the case."
    )
    o2_notif.save()
    o2_notif.transition_to(
        NOTIFICATION_STEP_DRAFTED, elise, enforce_permission=False,
    )
    filing_notif = o2_notif.record_filing(
        elise,
        submitted_at=inc2_detected + timedelta(hours=60),
        channel=NotificationChannel.PORTAL,
        subject="Notification NIS2 a 72 heures - dossier ANSSI-INC-2026-0412",
        content=o2_notif.content,
        recipient_name="ANSSI, guichet unique NIS2",
        external_reference="ANSSI-INC-2026-0412",
    )
    filing_notif.record_outcome(
        outcome=FilingOutcome.INFORMATION_REQUESTED,
        acknowledged_at=inc2_detected + timedelta(hours=62),
    )

    # Its clock started at the filing above, not at awareness : that is what
    # the `previous filing` anchor is for.
    o2_final = obligation_for(inc_vendor, NotificationRegime.NIS2_FINAL)
    o2_final.decided_by = elise
    o2_final.decided_at = inc2_detected + timedelta(hours=61)
    o2_final.transition_to(
        NOTIFICATION_STEP_REQUIRED, elise, enforce_permission=False,
        comment=(
            "Required : the final report is due one month after the 72-hour "
            "notification, and the investigation must produce the root cause "
            "and the outcome of the mitigation before then."
        ),
    )

    # Added by hand rather than generated : a contractual duty towards the
    # vendor that no template covers.
    o2_vendor = IncidentNotification(
        incident=inc_vendor,
        regime=NotificationRegime.CONTRACTUAL_SUPPLIER,
        recipient_kind=NotificationRecipientKind.SUPPLIER,
        recipient_supplier=sup_turbintech,
        obligation_reference="CTR-2022-018, security incident clause 14.3",
        content_requirements=(
            "Written statement of what was reached on our network through the "
            "vendor's platform, and the conditions for reopening the "
            "maintenance path."
        ),
        no_fixed_deadline=True,
        source=ObligationSource.MANUAL,
        created_by=elise,
    )
    o2_vendor.save()
    o2_vendor.transition_to(
        NOTIFICATION_STEP_ASSESSED, elise, enforce_permission=False,
    )
    o2_vendor.decided_by = elise
    o2_vendor.decided_at = inc2_detected + timedelta(hours=22)
    o2_vendor.transition_to(
        NOTIFICATION_STEP_REQUIRED, elise, enforce_permission=False,
        comment=(
            "Required by clause 14.3 of the maintenance contract, and needed "
            "in any case to agree the conditions for reopening the path."
        ),
    )
    o2_vendor.channel = NotificationChannel.EMAIL
    o2_vendor.content = (
        "Formal notice to TurbinTech under clause 14.3 : the two unscheduled "
        "sessions reached the Normandy control room network from the vendor's "
        "maintenance platform. The maintenance path stays closed until the "
        "operator accounts are enrolled in multi-factor authentication and "
        "every session is recorded and made available to us."
    )
    o2_vendor.save()
    o2_vendor.transition_to(
        NOTIFICATION_STEP_DRAFTED, elise, enforce_permission=False,
    )
    o2_vendor.record_filing(
        elise,
        submitted_at=inc2_detected + timedelta(hours=26),
        channel=NotificationChannel.EMAIL,
        subject="Formal notice - clause 14.3, CTR-2022-018",
        content=o2_vendor.content,
        recipient_name="TurbinTech GmbH, account team and CSIRT",
        external_reference="LTR-2026-0033",
    )
    # The contractual customer obligation on this incident is deliberately left
    # undecided : a live file has open questions, and an unanswered obligation
    # must be visible rather than absent.

    # --- the chronology ---------------------------------------------------
    # Hand-written entries sit beside the ones the platform appended from each
    # transition. They are backdated to the real-world time of the act, which
    # is what the chronology is read in.
    tl_call = IncidentTimelineEntry.objects.create(
        incident=inc_portal, occurred_at=inc1_detected,
        entry_type=TimelineEntryKind.EXTERNAL_INPUT,
        summary="Customer calls the service desk about another account's invoice",
        detail=(
            "Call taken at 18:40. The customer reproduced the behaviour twice "
            "while on the line and sent a screenshot of the PDF header."
        ),
        author=ines, is_evidence=True,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_portal, occurred_at=inc1_detected + timedelta(hours=2),
        entry_type=TimelineEntryKind.OBSERVATION,
        summary="Reproduced on pre-production against release 4.12.1",
        detail=(
            "The invoice download endpoint resolves the document identifier "
            "without checking that it belongs to the authenticated contract."
        ),
        author=marc,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_portal, occurred_at=inc1_awareness,
        entry_type=TimelineEntryKind.DECISION,
        summary="DPO qualifies the report as a possible personal data breach",
        detail=(
            "Legal awareness within the meaning of Art. 33(1) is set here, and "
            "the 72-hour clock runs from this point. The gap with the "
            "technical detection is recorded on the incident."
        ),
        author=amelia, is_evidence=True,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_portal, occurred_at=inc1_awareness + timedelta(minutes=45),
        entry_type=TimelineEntryKind.ACTION,
        summary="Invoice download endpoint disabled at the CDN",
        detail="Verified from two customer accounts that no invoice downloads.",
        author=marc, related_action=act_disable,
    )
    tl_scale = IncidentTimelineEntry.objects.create(
        incident=inc_portal,
        occurred_at=inc1_awareness + timedelta(hours=2, minutes=10),
        entry_type=TimelineEntryKind.EVIDENCE,
        summary="Access logs extracted and sealed; first count of the exposure",
        detail=(
            "First read of the extract suggests around 20 cross-account reads."
        ),
        author=marc, related_action=act_logs, related_evidence=evid_logs,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_portal, occurred_at=inc1_awareness + timedelta(hours=5),
        entry_type=TimelineEntryKind.ACTION,
        summary="Release 4.12.2 deployed and the endpoint re-enabled",
        detail=(
            "Authorisation test suite run against production data before "
            "re-enabling."
        ),
        author=marc, related_action=act_patch,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_portal, occurred_at=inc1_awareness + timedelta(hours=6),
        entry_type=TimelineEntryKind.ESCALATION,
        summary="Executive Committee briefed on the customer notification plan",
        author=elise,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_portal,
        occurred_at=inc1_awareness + timedelta(hours=2, minutes=10),
        entry_type=TimelineEntryKind.CORRECTION,
        summary="Correction : 15 cross-account reads, not around 20",
        detail=(
            "The forensic analysis of the sealed extract counts 15 reads "
            "across 3 contracts. The earlier figure was a first count taken "
            "before duplicate requests were collapsed."
        ),
        correction_reason=(
            "The first count was taken from a raw line count, which double "
            "counted retried downloads. The corrected figure is the one "
            "notified to the CNIL."
        ),
        superseded_entry=tl_scale,
        author=marc, related_evidence=evid_logs, is_evidence=True,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_portal,
        occurred_at=inc1_awareness + timedelta(days=1, hours=4),
        entry_type=TimelineEntryKind.COMMUNICATION,
        summary="Customer notice sent to 1 214 customers and published in the portal",
        author=ines, related_action=act_notice,
    )

    IncidentTimelineEntry.objects.create(
        incident=inc_vendor, occurred_at=inc2_detected,
        entry_type=TimelineEntryKind.EXTERNAL_INPUT,
        summary="TurbinTech CSIRT notifies the compromise of its maintenance platform",
        detail=(
            "Notification received at 20:15 with a list of indicators of "
            "compromise and the sites reached. Voltara is named."
        ),
        author=elise, is_evidence=True,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_vendor, occurred_at=inc2_detected + timedelta(minutes=50),
        entry_type=TimelineEntryKind.OBSERVATION,
        summary="Two unscheduled vendor sessions found in the firewall logs",
        detail=(
            "Both outside any maintenance window, both from the address the "
            "vendor flagged."
        ),
        author=marc,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_vendor, occurred_at=inc2_detected + timedelta(hours=1, minutes=10),
        entry_type=TimelineEntryKind.ACTION,
        summary="Vendor maintenance tunnel closed at the perimeter",
        author=marc, related_action=act_tunnel,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_vendor, occurred_at=inc2_detected + timedelta(hours=2),
        entry_type=TimelineEntryKind.DECISION,
        summary="Crisis cell decides to isolate the vendor VLAN despite the supervision loss",
        detail=(
            "Local control is unaffected and the plant can run blind for a "
            "shift; keeping the path open while an attacker holds vendor "
            "credentials was judged the larger risk."
        ),
        author=thomas, related_action=act_isolate, is_evidence=True,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_vendor, occurred_at=inc2_detected + timedelta(hours=3, minutes=20),
        entry_type=TimelineEntryKind.EVIDENCE,
        summary="Memory image of the OT jump host acquired and sealed",
        author=marc, related_action=act_image, related_evidence=evid_memory,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_vendor, occurred_at=inc2_detected + timedelta(hours=18),
        entry_type=TimelineEntryKind.COMMUNICATION,
        summary="NIS2 early warning filed with the ANSSI",
        author=elise,
    )

    IncidentTimelineEntry.objects.create(
        incident=inc_exercise, occurred_at=inc3_start,
        entry_type=TimelineEntryKind.OBSERVATION,
        summary="Exercise starts : simulated mass encryption on the file server",
        detail="Injects handed to the room in sealed envelopes, one per hour.",
        author=elise,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_exercise, occurred_at=inc3_start + timedelta(hours=1, minutes=52),
        entry_type=TimelineEntryKind.ACTION,
        summary="File server isolation walked through on the real console",
        detail=(
            "22 minutes against the 15 assumed by the runbook, because the "
            "console credentials were in a vault nobody in the room could open."
        ),
        author=marc, related_action=ex_isolate, is_evidence=True,
    )
    IncidentTimelineEntry.objects.create(
        incident=inc_exercise, occurred_at=inc3_start + timedelta(hours=4, minutes=10),
        entry_type=TimelineEntryKind.DECISION,
        summary="Nobody could state the recovery time objective of the file share",
        detail=(
            "The runbook does not carry it and the asset record was not "
            "consulted. Logged as the exercise's main finding."
        ),
        author=elise, related_action=ex_restore, is_evidence=True,
    )

    # --- the A.5.27 reviews -----------------------------------------------
    _phase("Post-incident reviews and lessons learned...")

    # The remaining phase clocks, pre-filled so the file reads as the four-day
    # incident it was rather than as one whose every phase landed on the second
    # the seed ran. The transitions below are real and stamp only what is blank.
    inc_portal.contained_at = inc1_awareness + timedelta(minutes=45)
    inc_portal.eradicated_at = inc1_awareness + timedelta(hours=5)
    inc_portal.recovered_at = inc1_awareness + timedelta(hours=7)
    inc_portal.closed_at = NOW - timedelta(hours=8)
    inc_portal.save()
    inc_portal.transition_to(
        INCIDENT_STEP_CONTAINED, marc, enforce_permission=False,
    )
    inc_portal.transition_to(
        INCIDENT_STEP_ERADICATED, marc, enforce_permission=False,
    )
    inc_portal.transition_to(
        INCIDENT_STEP_RECOVERED, marc, enforce_permission=False,
    )
    inc_portal.transition_to(
        INCIDENT_STEP_PIR, elise, enforce_permission=False,
    )

    ap_portal_authz = ComplianceActionPlan.objects.create(
        name="Add cross-account authorisation tests to the portal pipeline",
        description=(
            "Corrective action from the post-incident review of the portal "
            "invoice exposure."
        ),
        gap_description=(
            "No automated test asserts that a document belongs to the "
            "authenticated contract, so an authorisation regression ships "
            "unnoticed."
        ),
        remediation_plan=(
            "Write the cross-account assertion suite, run it in the release "
            "pipeline as a blocking gate, and extend it to every endpoint that "
            "resolves a document identifier."
        ),
        priority="high", owner=marc, created_by=elise,
        start_date=days_ago(4), target_date=days_ahead(38),
        progress_percentage=30, status="to_implement",
    )
    ap_portal_authz.scopes.set([scope_cust, scope_it])
    ap_portal_authz.requirements.set([gdpr_reqs["GDPR-32"], iso_reqs["A.8.7"]])
    ap_portal_authz.assignees.set([marc])

    f_portal = Finding.objects.create(
        finding_type="major_nc", assessor=elise, created_by=elise,
        description=(
            "An authorisation regression reached production and exposed "
            "personal data for fourteen days : the release pipeline carries no "
            "test asserting document ownership, and the portal's access logs "
            "were not monitored for cross-account reads."
        ),
        recommendation=(
            "Make the cross-account assertion suite a blocking gate and add a "
            "detection rule on cross-account document reads."
        ),
        evidence=(
            "Sealed access log extract and the release diff of 4.12.1."
        ),
    )
    f_portal.requirements.set([gdpr_reqs["GDPR-32"], iso_reqs["A.8.16"]])
    ap_portal_authz.findings.set([f_portal])

    pir_portal = inc_portal.post_incident_review
    pir_portal.response_plan = irp
    pir_portal.scheduled_date = days_ago(2)
    pir_portal.held_at = NOW - timedelta(days=1, hours=6)
    pir_portal.facilitator = elise
    pir_portal.root_cause_method = RootCauseMethod.FIVE_WHYS
    pir_portal.root_cause = (
        "The ownership assertion on the invoice endpoint was removed during a "
        "refactor because it duplicated a check the new document service was "
        "expected to perform, and that expectation was never verified. Nothing "
        "in the pipeline tests authorisation across accounts, so the "
        "regression shipped and stayed invisible until a customer noticed it."
    )
    pir_portal.contributing_factors = (
        "The refactor was reviewed by one developer under release pressure; "
        "the portal's access logs are collected but no rule looks for "
        "cross-account reads; the defect only shows with two accounts, which "
        "no test fixture provides."
    )
    pir_portal.detection_gap = (
        "Fourteen days between the release and the first report, and the "
        "report came from a customer rather than from a control. Any of three "
        "controls could have caught it earlier : an authorisation test, a "
        "detection rule on cross-account reads, or the code review."
    )
    pir_portal.containment_assessment = (
        "Containment was fast once the defect was qualified : 45 minutes to "
        "disable the endpoint and five hours to ship the fix. The fifteen "
        "hours between the customer call and the qualification is the part "
        "worth fixing, and it is also what made the CNIL filing late."
    )
    pir_portal.what_went_well = (
        "The service desk kept the customer's screenshot and the call notes; "
        "the log extract was sealed before rotation, which is what allowed the "
        "exposure to be bounded exactly; the DPO drafted the customer notice "
        "the same day."
    )
    pir_portal.what_failed = (
        "The out-of-hours path : a call describing a possible data exposure "
        "was handled as a functional defect overnight. The 72-hour clock was "
        "then already running against a team that did not know it."
    )
    pir_portal.recurrence_likelihood = Criticality.MEDIUM
    pir_portal.similar_incidents_checked = True
    pir_portal.risk_reassessment_required = True
    pir_portal.response_plan_update_required = True
    pir_portal.training_required = True
    pir_portal.effectiveness_review_date = days_ahead(45)
    pir_portal.save()
    pir_portal.participants.set([elise, amelia, marc, ines, david])
    pir_portal.raised_findings.set([f_portal])
    pir_portal.corrective_action_plans.set([ap_portal_authz])
    pir_portal.failed_controls.set([gdpr_reqs["GDPR-32"], iso_reqs["A.8.16"]])
    pir_portal.controls_to_strengthen.set([iso_reqs["A.6.8"], iso_reqs["A.8.15"]])
    pir_portal.identified_risks.set([r_breach])
    pir_portal.identified_vulnerabilities.set([
        vuln_objs["Outdated TLS configuration on customer portal"],
    ])
    pir_portal.transition_to(
        REVIEW_STEP_IN_PROGRESS, elise, enforce_permission=False,
    )
    pir_portal.transition_to(
        REVIEW_STEP_SUBMITTED, elise, enforce_permission=False,
    )
    pir_portal.transition_to(
        REVIEW_STEP_APPROVED, david, enforce_permission=False,
        comment=(
            "Approved. The out-of-hours qualification path is the change that "
            "matters : it is what made the notification late, and it is "
            "carried into the response plan revision."
        ),
    )

    # The review's verdict on the steps actually taken (A.5.27), recorded once
    # the review is approved.
    act_disable.effectiveness = EffectivenessVerdict.EFFECTIVE
    act_disable.save()
    act_logs.effectiveness = EffectivenessVerdict.EFFECTIVE
    act_logs.save()
    act_notice.effectiveness = EffectivenessVerdict.PARTIALLY_EFFECTIVE
    act_notice.save()

    inc_portal.transition_to(
        INCIDENT_STEP_CLOSED, elise, enforce_permission=False,
        comment=(
            "Closed : the review is approved, every notification obligation "
            "carries a decision, and every evidence item is sealed and in "
            "retention. The corrective action and the effectiveness "
            "verification stay open on their own registers."
        ),
    )

    # The exercise's review, taken all the way to the clause 10.2 f)
    # effectiveness verification.
    isms_change_ir = IsmsChange.objects.create(
        review=mr_closed, change_type="process",
        title="Name a deputy incident manager and publish the vault break-glass",
        description=(
            "The annual exercise showed the response depends on one person "
            "holding both the decision and the console credentials."
        ),
        impact_analysis=(
            "Touches the incident response plan, the on-call roster and the "
            "credential vault procedure."
        ),
        owner=marc, status="approved",
        target_date=days_ahead(30),
    )
    isms_change_ir.affected_scopes.set([scope_group, scope_it])
    isms_change_ir.affected_frameworks.set([fw_iso])

    f_exercise = Finding.objects.create(
        finding_type="minor_nc", assessor=elise, created_by=elise,
        description=(
            "The incident response plan names one incident manager and no "
            "deputy, and the console credentials needed for containment are in "
            "a vault the on-call team cannot open. The exercise lost 40 "
            "minutes to both."
        ),
        recommendation=(
            "Name a deputy in the plan, add a break-glass procedure to the "
            "vault and re-run the containment step of the exercise."
        ),
        evidence="Exercise chronology and the timing recorded on each step.",
    )
    f_exercise.requirements.set([iso_reqs["A.5.24"], iso_reqs["A.5.26"]])
    ap_ot_exercise.findings.add(f_exercise)

    pir_exercise = inc_exercise.post_incident_review
    pir_exercise.response_plan = irp
    pir_exercise.scheduled_date = (inc3_start + timedelta(days=1)).date()
    pir_exercise.held_at = inc3_start + timedelta(days=1)
    pir_exercise.facilitator = elise
    pir_exercise.root_cause_method = RootCauseMethod.TIMELINE_ANALYSIS
    pir_exercise.root_cause = (
        "The plan concentrates the response on a single named incident manager "
        "and assumes the console credentials are reachable by whoever is "
        "on call. Neither assumption held during the exercise."
    )
    pir_exercise.contributing_factors = (
        "No deputy in the escalation matrix; no break-glass procedure on the "
        "credential vault; recovery objectives absent from the runbooks."
    )
    pir_exercise.detection_gap = (
        "Not applicable : the detection was injected by the scenario. The "
        "exercise deliberately did not test detection."
    )
    pir_exercise.containment_assessment = (
        "Containment was reached in 1h52 against the 1h the plan assumes, and "
        "the gap is entirely credential access."
    )
    pir_exercise.what_went_well = (
        "The escalation matrix was followed to the letter, the crisis cell "
        "convened in eleven minutes and the legal and communication teams "
        "worked from the same chronology as the technical team."
    )
    pir_exercise.what_failed = (
        "Single point of accountability on the incident manager, credential "
        "access under time pressure, and no pre-approved customer wording."
    )
    pir_exercise.recurrence_likelihood = Criticality.HIGH
    pir_exercise.similar_incidents_checked = True
    pir_exercise.response_plan_update_required = True
    pir_exercise.training_required = True
    pir_exercise.effectiveness_review_date = days_ago(3)
    pir_exercise.effectiveness_reviewed_at = NOW - timedelta(days=3)
    pir_exercise.effectiveness_reviewed_by = sofia
    pir_exercise.effectiveness_verdict = EffectivenessVerdict.PARTIALLY_EFFECTIVE
    pir_exercise.effectiveness_notes = (
        "Verified by the internal auditor : the deputy incident manager is "
        "named in the on-call roster and the break-glass procedure is "
        "published and was tested once. The recovery objectives are still "
        "missing from two of the four runbooks, so the action is only "
        "partially effective and stays open."
    )
    pir_exercise.save()
    pir_exercise.participants.set([elise, marc, thomas, ines, david, sofia])
    pir_exercise.raised_findings.set([f_exercise])
    pir_exercise.corrective_action_plans.set([ap_ot_exercise])
    pir_exercise.failed_controls.set([iso_reqs["A.5.24"]])
    pir_exercise.controls_to_strengthen.set([iso_reqs["A.5.26"], iso_reqs["A.5.29"]])
    pir_exercise.identified_risks.set([r_ransomware])
    pir_exercise.isms_changes.set([isms_change_ir])
    pir_exercise.transition_to(
        REVIEW_STEP_IN_PROGRESS, elise, enforce_permission=False,
    )
    pir_exercise.transition_to(
        REVIEW_STEP_SUBMITTED, elise, enforce_permission=False,
    )
    pir_exercise.transition_to(
        REVIEW_STEP_APPROVED, david, enforce_permission=False,
        comment=(
            "Approved. The exercise did what it was for : it found a single "
            "point of failure in the response before a real incident did."
        ),
    )
    pir_exercise.transition_to(
        REVIEW_STEP_VERIFIED, sofia, enforce_permission=False,
        comment=(
            "Effectiveness verified three weeks after approval : the deputy is "
            "named and the break-glass procedure works, the runbook recovery "
            "objectives are not yet complete."
        ),
    )
    ex_isolate.effectiveness = EffectivenessVerdict.PARTIALLY_EFFECTIVE
    ex_isolate.save()
    ex_comms.effectiveness = EffectivenessVerdict.EFFECTIVE
    ex_comms.save()

    # Closing the exercise is what writes the A.5.24 plan-testing evidence onto
    # the response plan : `last_exercise_date` has no other writer, and a
    # hand-typed one would be worth nothing.
    inc_exercise.transition_to(
        INCIDENT_STEP_CLOSED, elise, enforce_permission=False,
        comment=(
            "Exercise closed. Two findings raised on the clause 10.2 register, "
            "the response plan revision is scheduled, and the plan's testing "
            "evidence is stamped from this closure."
        ),
    )

    # ============================================================ documents
    # Module 7 : the governed policy set (ISO/IEC 27001:2022 clauses 5.2, 7.5,
    # A.5.1). Every document and version reaches its step through
    # `transition_to(..., enforce_permission=False)` and every acknowledgement
    # through `acknowledge()`, never by assigning `workflow_state` : the
    # supersession of a version (RG-DOC-01), the closure of its campaign
    # (RG-DOC-18) and the approval stamps (RG-DOC-07) are the side effects of
    # those calls, so the demo carries the trail an auditor reads.
    #
    # The register pre-dates the platform, so once the trail exists the dates it
    # stamped "now" are replayed onto the historical calendar (approval,
    # supersession, launch, acknowledgement, and the matching lifecycle events).
    # Only timestamps move; no step is ever written.
    _phase("Documents register, versions and acknowledgement campaigns...")
    from django.contrib.contenttypes.models import ContentType as _CT

    from core.models import LifecycleEvent

    def mini_pdf(title, lines):
        """A small, valid one-page PDF (correct xref offsets), for the signed copy."""
        def esc(text):
            return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = ["BT", "/F1 18 Tf", "72 760 Td", f"({esc(title)}) Tj", "/F1 11 Tf"]
        for line in lines:
            stream += ["0 -22 Td", f"({esc(line)}) Tj"]
        stream.append("ET")
        content = "\n".join(stream).encode("latin-1")
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        ]
        out = bytearray(b"%PDF-1.4\n")
        offsets = []
        for number, body in enumerate(objects, 1):
            offsets.append(len(out))
            out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
        for offset in offsets:
            out += f"{offset:010d} 00000 n \n".encode()
        out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)

    def at(day, hour=10):
        """A timezone-aware moment on a demo calendar day."""
        from datetime import datetime as _datetime, time as _time

        return timezone.make_aware(_datetime.combine(day, _time(hour=hour)))

    def replay_event(obj, to_step, when):
        LifecycleEvent.objects.filter(
            content_type=_CT.objects.get_for_model(type(obj)), object_id=str(obj.pk), to_step=to_step,
        ).update(created_at=when)

    def mk_version(policy, label, content, *, effective, summary="", pdf=None):
        version = PolicyVersion(
            policy=policy, version_label=label, content=content, change_summary=summary,
            effective_from=effective, created_by=policy.owner,
        )
        if pdf is not None:
            version.set_pdf(pdf, f"{policy.reference.lower()}-v{label}.pdf")
        version.full_clean()
        version.save()
        return version

    def approve_version(version, approver, approved_on, comment=None):
        """Submit and approve a draft version, then replay its approval date."""
        callers_policy = version.policy
        version.transition_to(VERSION_IN_REVIEW, version.policy.owner, enforce_permission=False)
        version.transition_to(VERSION_IN_FORCE, approver, comment=comment, enforce_permission=False)
        when = at(approved_on)
        PolicyVersion.objects.filter(pk=version.pk).update(approved_at=when)
        replay_event(version, VERSION_IN_REVIEW, when - timedelta(days=6))
        replay_event(version, VERSION_IN_FORCE, when)
        # The version it superseded left `in_force` in the same transaction.
        previous = PolicyVersion.objects.filter(superseded_by=version).first()
        if previous is not None:
            PolicyVersion.objects.filter(pk=previous.pk).update(superseded_at=when)
            replay_event(previous, VERSION_SUPERSEDED, when)
        policy = Policy.objects.get(pk=version.policy_id)
        if previous is None:
            # The first version in force activated the document (RG-DOC-09).
            replay_event(policy, POLICY_ACTIVE, when)
        Policy.objects.filter(pk=policy.pk).update(last_reviewed_at=when)
        policy.refresh_from_db()
        policy.refresh_review_date()
        version.refresh_from_db()
        # The caller's own document instance follows (activation, review dates).
        callers_policy.refresh_from_db()
        return version

    def mk_policy(title, doc_type, owner, *, summary, reqs=(), roles=(), parent=None,
                  classification="internal", frequency=12, override=None, tags=()):
        policy = Policy(
            title=title, document_type=doc_type, summary=summary, owner=owner, approver=david,
            classification=classification, parent=parent, review_frequency_months=frequency,
            next_review_override=override, created_by=owner,
        )
        policy.full_clean()
        policy.save()
        policy.scopes.set([scope_group])
        policy.linked_requirements.set([iso_reqs[r] for r in reqs if r in iso_reqs])
        policy.applies_to_roles.set(list(roles))
        policy.tags.set(list(tags))
        return policy

    # --- The information security policy : three versions -----------------
    pol_isms = mk_policy(
        "Information security policy", DocumentType.POLICY, elise,
        summary=(
            "Top-level policy of the Voltara ISMS : objectives, commitment of "
            "the executive committee, roles and the framework of topic-specific policies."
        ),
        reqs=["A.5.1", "A.5.2", "A.5.4"], roles=[role_ciso], classification="public",
        tags=[tag_nis2, tag_critical],
    )
    isms_text_v1 = (
        "<h2>1. Purpose</h2><p>Voltara Energy protects the confidentiality, integrity and "
        "availability of the information that supports the production and distribution of "
        "renewable energy.</p><h2>2. Scope</h2><p>All entities, sites, employees and "
        "contractors of the Voltara group.</p><h2>3. Commitments</h2><ul><li>Comply with "
        "legal, regulatory and contractual requirements.</li><li>Manage information "
        "security risks.</li><li>Continually improve the ISMS.</li></ul>"
    )
    isms_v1 = mk_version(pol_isms, "1.0", isms_text_v1, effective=years_ago(3))
    approve_version(isms_v1, david, years_ago(3))
    isms_v2 = pol_isms.new_version(elise, bump="major")
    isms_v2.content = isms_text_v1 + (
        "<h2>4. Industrial systems</h2><p>Operational technology (SCADA, plant control) is "
        "covered by this policy and by the OT security standard.</p>"
    )
    isms_v2.change_summary = "Extends the scope to operational technology and aligns with ISO/IEC 27001:2022."
    isms_v2.effective_from = years_ago(1)
    isms_v2.save()
    approve_version(isms_v2, david, years_ago(1))

    # Campaign on 2.0 : it closes by itself when 2.1 is put in force (RG-DOC-18).
    contributors = Group.objects.get(name="Contributeur")
    camp_isms = AcknowledgementCampaign.objects.create(
        name="Information security policy 2.0 : annual acknowledgement",
        policy_version=isms_v2, created_by=elise,
        message="Please read the updated information security policy, now covering our industrial systems.",
        due_date=days_ahead(10),
    )
    camp_isms.scopes.set([scope_group])
    camp_isms.audience_groups.set([contributors])
    camp_isms.audience_users.set([amelia, sofia])
    camp_isms.transition_to(CAMPAIGN_RUNNING, elise, enforce_permission=False)
    for person, channel in [(marc, AcknowledgementChannel.WEB), (thomas, AcknowledgementChannel.WEB),
                            (amelia, AcknowledgementChannel.API), (ines, AcknowledgementChannel.MCP)]:
        camp_isms.acknowledgements.get(user=person).acknowledge(person, channel=channel)

    isms_v3 = pol_isms.new_version(elise, bump="minor")
    isms_v3.content = isms_v2.content.replace(
        "<li>Continually improve the ISMS.</li>",
        "<li>Continually improve the ISMS.</li><li>Report every security event without delay.</li>",
    )
    isms_v3.change_summary = "Adds the duty to report security events (NIS2 article 23) and the signed copy."
    isms_v3.effective_from = months_ago(3)
    isms_v3.clear_pdf()
    isms_v3.set_pdf(mini_pdf("Voltara Energy - Information security policy 2.1", [
        "Approved by the executive committee.",
        "Signed copy of record. The text in Cairn is the reference.",
    ]), "voltara-information-security-policy-2.1.pdf")
    isms_v3.save()
    approve_version(isms_v3, david, months_ago(3), comment="Approved at the executive committee.")
    # Replay the closed campaign onto its own calendar.
    camp_isms.refresh_from_db()
    AcknowledgementCampaign.objects.filter(pk=camp_isms.pk).update(
        launched_at=at(years_ago(1) + timedelta(days=7)),
        due_date=years_ago(1) + timedelta(days=37),
        closed_at=at(months_ago(3)),
    )
    replay_event(camp_isms, CAMPAIGN_RUNNING, at(years_ago(1) + timedelta(days=7)))
    replay_event(camp_isms, CAMPAIGN_CLOSED, at(months_ago(3)))
    for offset, row in enumerate(camp_isms.acknowledgements.filter(status=AcknowledgementStatus.ACKNOWLEDGED)):
        PolicyAcknowledgement.objects.filter(pk=row.pk).update(
            acknowledged_at=at(years_ago(1) + timedelta(days=9 + offset * 3)),
        )
    PolicyAcknowledgement.objects.filter(campaign=camp_isms).update(
        requested_at=at(years_ago(1) + timedelta(days=7)),
    )

    # --- Topic-specific policies, a charter and procedures -----------------
    pol_access = mk_policy(
        "Access control policy", DocumentType.POLICY, marc,
        summary="Rules for granting, reviewing and revoking access to Voltara information systems.",
        reqs=["A.5.15", "A.5.16", "A.5.18", "A.8.2"], parent=pol_isms,
        override=days_ahead(21), tags=[tag_cloud],
    )
    access_v1 = mk_version(pol_access, "1.0", (
        "<h2>Principles</h2><ul><li>Least privilege and need to know.</li><li>Named accounts "
        "only; shared accounts are forbidden.</li><li>Quarterly review of privileged access.</li>"
        "</ul><h2>Joiners, movers, leavers</h2><p>HR triggers every change; IT applies it within "
        "one business day.</p>"
    ), effective=months_ago(10))
    approve_version(access_v1, elise, months_ago(10))

    charter = mk_policy(
        "Acceptable use charter", DocumentType.CHARTER, ines,
        summary="What every employee and contractor commits to when using Voltara information systems.",
        reqs=["A.5.10", "A.6.3"], parent=pol_isms, roles=[role_irl],
    )
    charter_v1 = mk_version(charter, "1.0", (
        "<p>I use Voltara equipment and accounts for professional purposes, protect my "
        "credentials, lock my session, report any suspicious event to the SOC and never "
        "install unapproved software.</p>"
    ), effective=months_ago(2))
    approve_version(charter_v1, elise, months_ago(2))

    pol_ops = mk_policy(
        "IT operations security policy", DocumentType.POLICY, marc,
        summary="Operating rules for the corporate and industrial information systems.",
        reqs=["A.5.37", "A.8.9"], parent=pol_isms,
    )
    ops_v1 = mk_version(pol_ops, "1.0", (
        "<p>Operations follow documented procedures, changes go through the change advisory "
        "board, and every production system is backed up and monitored.</p>"
    ), effective=months_ago(14))
    approve_version(ops_v1, elise, months_ago(14))
    # Reviewed a year on, kept unchanged (RG-DOC-13).
    pol_ops.record_review(elise, "Annual review : still accurate, no change required.")
    Policy.objects.filter(pk=pol_ops.pk).update(last_reviewed_at=at(months_ago(2)))
    pol_ops.refresh_from_db()
    pol_ops.refresh_review_date()

    # Overdue : a six-month review cycle that nobody closed (RG-DOC-12).
    proc_backup = mk_policy(
        "Backup and restore procedure", DocumentType.PROCEDURE, thomas,
        summary="How production and plant data is backed up, protected and restored.",
        reqs=["A.8.13"], parent=pol_ops, frequency=6,
    )
    backup_v1 = mk_version(proc_backup, "1.0", (
        "<ol><li>Daily incremental and weekly full backups of every production system.</li>"
        "<li>One immutable, offline copy per week (ransomware protection).</li>"
        "<li>Quarterly restore test, recorded in the operations log.</li></ol>"
    ), effective=months_ago(8))
    approve_version(backup_v1, marc, months_ago(8))

    proc_ir = mk_policy(
        "Incident response procedure", DocumentType.PROCEDURE, marc,
        summary="Detection, triage, containment, notification and lessons learned (A.5.24 to A.5.28).",
        reqs=["A.5.24", "A.5.25", "A.5.26"], parent=pol_isms, roles=[role_irl, role_soc],
    )
    ir_v1 = mk_version(proc_ir, "1.0", (
        "<p>Any security event is reported to the SOC. The incident manager qualifies it, "
        "opens an incident file and drives the response until closure.</p>"
    ), effective=months_ago(11))
    approve_version(ir_v1, elise, months_ago(11))
    # The revision the exercise called for, submitted and awaiting approval.
    ir_v2 = proc_ir.new_version(marc, bump="minor")
    ir_v2.content = ir_v1.content + "<p>A deputy incident manager is named for every on-call week.</p>"
    ir_v2.change_summary = "Names a deputy incident manager and publishes the vault break-glass procedure."
    ir_v2.save()
    ir_v2.transition_to(VERSION_IN_REVIEW, marc, enforce_permission=False)

    # A document still being written : draft, no version in force.
    std_crypto = mk_policy(
        "Cryptography standard", DocumentType.STANDARD, julien,
        summary="Approved algorithms, key lengths and key management rules.",
        reqs=["A.8.24"], parent=pol_isms,
    )
    mk_version(std_crypto, "0.1", (
        "<p>Draft : TLS 1.2 minimum, AES-256 for data at rest, keys held in the HSM.</p>"
    ), effective=None)
    assert std_crypto.workflow_state == POLICY_DRAFT

    # --- The running campaign : the acceptable use charter -----------------
    camp_charter = AcknowledgementCampaign.objects.create(
        name="Acceptable use charter : all staff",
        policy_version=charter_v1, created_by=ines,
        message="Every employee confirms the acceptable use charter once a year.",
        statement="I have read {title} version {label} and I will apply it in my daily work.",
        due_date=days_ahead(5),
    )
    camp_charter.scopes.set([scope_group])
    camp_charter.audience_users.set([elise, david, amelia, sofia])
    camp_charter.audience_groups.set([contributors])
    camp_charter.audience_roles.set([role_irl])
    camp_charter.transition_to(CAMPAIGN_RUNNING, elise, enforce_permission=False)
    for person, channel in [(david, AcknowledgementChannel.WEB), (marc, AcknowledgementChannel.WEB),
                            (thomas, AcknowledgementChannel.API)]:
        camp_charter.acknowledgements.get(user=person).acknowledge(person, channel=channel)
    camp_charter.acknowledgements.get(user=sofia).excuse(
        ines, "On parental leave until next quarter; will acknowledge on return.",
    )
    # A reminder already went out to Julien (the one field a pending row may change).
    reminded = camp_charter.acknowledgements.get(user=julien)
    reminded.last_reminded_at = NOW - timedelta(days=1)
    reminded.save()
    assert camp_charter.acknowledgements.get(user=elise).is_pending

    # --- Management review : ISMS changes linked to the documents ----------
    isms_change_ir.affected_documents.set([proc_ir])
    isms_change_access = IsmsChange.objects.create(
        review=mr_next, change_type="policy",
        title="Tighten privileged access reviews",
        description="Move privileged access reviews from quarterly to monthly for OT administrators.",
        impact_analysis="Touches the access control policy and the OT administration procedure.",
        affected_policies="Access control policy (section Principles)",
        owner=marc, status="proposed", target_date=days_ahead(45),
    )
    isms_change_access.affected_scopes.set([scope_group])
    isms_change_access.affected_frameworks.set([fw_iso])
    isms_change_access.affected_documents.set([pol_access])

    # --- Predefined indicators fed by the register -------------------------
    for name, source in [
        ("Documents overdue for review", "policies_overdue_review"),
        ("Document acknowledgement rate", "acknowledgement_rate"),
    ]:
        fmt, unit = ("number", "") if source == "policies_overdue_review" else ("number", "%")
        ind = Indicator.objects.create(
            name=name, indicator_type="organizational", collection_method="internal",
            format=fmt, unit=unit, is_internal=True, internal_source=source,
            review_frequency="monthly", first_review_date=TODAY + timedelta(days=19),
            status="active", owner=elise, **approved(elise),
        )
        ind.scopes.set([scope_group])
        ind.record_measurement(ind.compute_internal_value(), recorded_by=elise)

    # ============================================================ controls
    # Module 8 : the Voltara controls register, bootstrapped from the ISO/IEC
    # 27001 Annex A framework (RG-CTL-05), then planned / implemented, linked
    # to the risks, plans, PACS measures, assets, objectives and documents it
    # serves, with tests and their validated runs. Every step goes through
    # `transition_to(..., enforce_permission=False)` (the seed's system path);
    # the validated runs keep segregation of duties (RG-CTL-11, the reviewer is
    # never the performer). The register pre-dates the platform, so review
    # stamps, activation dates and the matching lifecycle events are replayed
    # onto their historical dates afterwards, never by writing a state.
    _phase("Controls register, tests and runs...")
    from controls.constants import (
        CONTROL_IMPLEMENTED,
        CONTROL_PLANNED,
        CONTROL_RETIRED,
        RUN_IN_REVIEW,
        RUN_VALIDATED,
        RUN_WITHDRAWN,
        TEST_ACTIVE,
        ControlAutomation,
        ControlEffectiveness,
        ControlNature,
        ControlTestMethod,
        ControlTheme,
        RunResult,
    )
    from controls.models import Control, ControlTest, ControlTestEvidence, ControlTestRun
    from controls.services import create_controls_from_requirements
    from compliance.constants import FindingType
    from risks.models import PACSMeasure

    ctl_numbers = [
        "A.5.15", "A.5.17", "A.5.24", "A.5.30", "A.6.3", "A.7.2", "A.8.2", "A.8.5",
        "A.8.7", "A.8.8", "A.8.13", "A.8.15", "A.8.16", "A.8.20", "A.8.22", "A.8.24",
    ]
    ctl_created, _ctl_skipped = create_controls_from_requirements(
        fw_iso, elise, requirement_ids=[iso_reqs[n].pk for n in ctl_numbers],
    )
    assert len(ctl_created) == len(ctl_numbers), "Annex A controls already exist"
    ctl_by_req = {c.requirements.get().requirement_number: c for c in ctl_created}
    # Running it again creates nothing : every selected requirement is covered.
    assert create_controls_from_requirements(
        fw_iso, elise, requirement_ids=[iso_reqs[n].pk for n in ctl_numbers],
    )[0] == []

    tp_mfa = RiskTreatmentPlan.objects.get(name="Phishing-resistant MFA rollout")
    tp_portal = RiskTreatmentPlan.objects.get(name="Customer portal hardening")
    tp_mssp = RiskTreatmentPlan.objects.get(name="MSSP contract security uplift")

    # EBIOS RM workshop 5 : the PACS of the SCADA study, whose measures create
    # or reinforce controls.
    ebios_summary = ebios.ebios_summary
    ebios_summary.residual_risk_strategy = (
        "Once the plan is applied, a vendor compromise is contained to one plant. The residual risk of a "
        "fleet-wide loss of supervision is accepted for one strategic cycle and reviewed at each cycle."
    )
    ebios_summary.monitoring_plan = (
        "Share of vendor sessions recorded, time to restore the historian, findings of the yearly OT "
        "penetration test. A change of maintenance provider reopens workshop 3."
    )
    ebios_summary.pacs_summary = (
        "Two structuring measures : IT/OT segmentation at every plant, and privileged access management "
        "for OT administrators."
    )
    ebios_summary.next_strategic_cycle_date = days_ahead(200)
    ebios_summary.next_operational_cycle_date = days_ahead(60)
    ebios_summary.save()
    pacs_segmentation = PACSMeasure.objects.create(
        summary=ebios_summary, name="Deploy IT/OT segmentation firewalls at every plant",
        description="Zone and conduit firewalls between office IT, plant supervision and turbine networks.",
        measure_type="protection", priority="high", owner=thomas,
        start_date=days_ago(120), target_date=days_ahead(150), progress_percentage=40,
        cost_estimate=Decimal("150000.00"), expected_gain="Contains a vendor VPN compromise to one zone.",
        order=1, status="in_progress", **approved(thomas),
    )
    pacs_segmentation.linked_treatment_plans.set([tp_segmentation])
    pacs_segmentation.linked_requirements.set([iso_reqs["A.8.22"]])
    # The measure closes the gap workshop 1 found against the same rule.
    pacs_segmentation.linked_baseline_gaps.set(
        ebios.ebios_security_baseline.gaps.filter(reference_source__icontains="8.22")
    )
    pacs_pam = PACSMeasure.objects.create(
        summary=ebios_summary, name="Privileged access management for OT administrators",
        description="Vaulted, recorded sessions for every administrator of the supervision servers.",
        measure_type="protection", priority="high", owner=thomas,
        start_date=days_ago(200), target_date=days_ago(30), completion_date=days_ago(35),
        progress_percentage=100, order=2, status="completed", **approved(thomas),
    )
    pacs_pam.linked_requirements.set([iso_reqs["A.8.2"]])

    def ctl_set(number, *, name, description, theme, nature, automation, owner, scopes=None, tags=(),
                implemented=None, planned=False, requirements=(), risks=(), plans=(), pacs=(),
                assets=(), objectives=(), policies=()):
        control = ctl_by_req[number]
        control.name = name
        control.description = description
        control.theme = theme
        control.nature = nature
        control.automation = automation
        control.owner = owner
        control.implemented_on = implemented
        control.full_clean()
        control.save()
        if scopes:
            control.scopes.set(scopes)
        control.tags.set(list(tags))
        control.requirements.add(*requirements)
        control.risks.set(list(risks))
        control.treatment_plans.set(list(plans))
        control.pacs_measures.set(list(pacs))
        control.support_assets.set(list(assets))
        control.objectives.set(list(objectives))
        control.policies.set(list(policies))
        if planned:
            control.transition_to(CONTROL_PLANNED, elise, enforce_permission=False)
            replay_event(control, CONTROL_PLANNED, at(days_ago(60)))
        if implemented is not None:
            control.transition_to(CONTROL_IMPLEMENTED, elise, enforce_permission=False)
            replay_event(control, CONTROL_IMPLEMENTED, at(implemented))
        control.refresh_from_db()
        return control

    def ctl_test(control, name, *, method, frequency, tester, objective, procedure, criteria,
                 activated, first_due=None, activate=True):
        test = ControlTest.objects.create(
            control=control, name=name, objective=objective, method=method,
            procedure=procedure, acceptance_criteria=criteria, frequency_months=frequency,
            tester=tester, first_due_date=first_due, created_by=control.owner or elise,
        )
        if activate:
            test.transition_to(TEST_ACTIVE, elise, enforce_permission=False)
            ControlTest.objects.filter(pk=test.pk).update(activated_on=activated)
            replay_event(test, TEST_ACTIVE, at(activated))
            test.refresh_from_db()
            test.recompute_next_due_date()
        return test

    def ctl_run(test, performer, performed_on, result, *, reviewer=None, observations="", sample="",
                period=None, evidence=(), submit=True):
        """Record a run; submit it and, with a reviewer, validate it two days later."""
        run = ControlTestRun(
            test=test, performed_by=performer, performed_on=performed_on,
            period_start=period[0] if period else None, period_end=period[1] if period else None,
            sample_description=sample, result=result, observations=observations, created_by=performer,
        )
        run.full_clean()
        run.save()
        for file_name, content, description in evidence:
            ControlTestEvidence(
                run=run, file=ContentFile(content, name=file_name), original_filename=file_name,
                description=description, uploaded_by=performer,
            ).save()
        if not submit:
            return run
        run.transition_to(RUN_IN_REVIEW, performer, enforce_permission=False)
        replay_event(run, RUN_IN_REVIEW, at(performed_on, hour=16))
        if reviewer is not None:
            run.transition_to(RUN_VALIDATED, reviewer, enforce_permission=False)
            reviewed = at(min(performed_on + timedelta(days=2), TODAY), hour=11)
            ControlTestRun.objects.filter(pk=run.pk).update(reviewed_at=reviewed)
            replay_event(run, RUN_VALIDATED, reviewed)
        run.refresh_from_db()
        return run

    # --- Access, identity and authentication -------------------------------
    ctl_access = ctl_set(
        "A.5.15", name="Quarterly access review of business applications",
        description=(
            "<p>Every quarter, application owners review the accounts and roles of the ERP, the billing "
            "platform and the customer portal back office against the HR register, and revoke what is "
            "no longer justified.</p>"
        ),
        theme=ControlTheme.ORGANIZATIONAL, nature=ControlNature.DETECTIVE,
        automation=ControlAutomation.MANUAL, owner=ines, implemented=months_ago(20),
        requirements=[nis2_reqs["NIS2-21.i"]], risks=[r_insider], assets=[sa_erp, sa_ad],
        policies=[pol_access],
    )
    t_access = ctl_test(
        ctl_access, "Quarterly ERP access review", method=ControlTestMethod.INSPECTION,
        frequency=3, tester=ines, activated=months_ago(12),
        objective="Operating effectiveness : every active ERP account is justified.",
        procedure=(
            "Export the ERP accounts and roles, reconcile them with the HR leavers and movers of the "
            "quarter, and check each revocation ticket was closed."
        ),
        criteria="No active account of a leaver; every privileged role approved by its owner.",
    )
    ctl_run(t_access, ines, days_ago(110), RunResult.PASS, reviewer=elise,
            sample="412 accounts, 18 leavers and 9 movers of the quarter.",
            period=(days_ago(200), days_ago(111)))
    ctl_run(t_access, ines, days_ago(20), RunResult.PASS, reviewer=amelia,
            sample="418 accounts, 11 leavers and 6 movers of the quarter.",
            period=(days_ago(110), days_ago(21)),
            evidence=[(
                "erp-access-review.csv",
                b"account,role,owner_decision\nj.martin,AP clerk,kept\nl.girard,AP clerk,revoked (leaver)\n",
                "Reconciled export signed off by the ERP owner",
            )])

    ctl_secrets = ctl_set(
        "A.5.17", name="Password vault for shared and service accounts",
        description="<p>Shared, service and break-glass credentials live in the password vault, rotated on every staff departure.</p>",
        theme=ControlTheme.ORGANIZATIONAL, nature=ControlNature.PREVENTIVE,
        automation=ControlAutomation.SEMI_AUTOMATED, owner=marc, implemented=months_ago(16),
        assets=[sa_ad], policies=[pol_access],
    )
    t_secrets = ctl_test(
        ctl_secrets, "Vault coverage of service accounts", method=ControlTestMethod.REPERFORMANCE,
        frequency=6, tester=julien, activated=months_ago(10),
        objective="Design and operation : no service credential outside the vault.",
        procedure="List the Active Directory service accounts and check each one has a vault entry rotated within 12 months.",
        criteria="100% of service accounts vaulted; rotation older than 12 months on none.",
    )
    ctl_run(t_secrets, julien, days_ago(70), RunResult.PASS, reviewer=marc,
            sample="All 64 service accounts of the corporate domain.")

    ctl_mfa = ctl_set(
        "A.8.5", name="Multi-factor authentication on remote access",
        description="<p>Every remote access (VPN, webmail, collaboration suite, vendor maintenance) requires a second factor; FIDO2 keys for privileged and finance users.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.PREVENTIVE,
        automation=ControlAutomation.AUTOMATED, owner=marc, implemented=months_ago(9),
        tags=[tag_nis2], requirements=[nis2_reqs["NIS2-21.j"]],
        risks=[r_vpn, r_phishing], plans=[tp_mfa], assets=[sa_vpn, sa_collab],
        objectives=[obj_mfa], policies=[pol_access],
    )
    t_mfa = ctl_test(
        ctl_mfa, "Quarterly sample of remote logins", method=ControlTestMethod.INSPECTION,
        frequency=3, tester=julien, activated=months_ago(8),
        objective="Operating effectiveness : remote logins actually use a second factor.",
        procedure="Draw 25 remote logins of the quarter from the VPN and webmail logs and check each one used a second factor.",
        criteria="Every sampled login used a second factor.",
    )
    ctl_run(t_mfa, julien, days_ago(130), RunResult.PASS, reviewer=elise,
            sample="25 VPN and webmail logins drawn at random.", period=(days_ago(220), days_ago(131)))
    run_mfa_fail = ctl_run(
        t_mfa, julien, days_ago(38), RunResult.FAIL, reviewer=elise,
        sample="25 VPN and webmail logins drawn at random.", period=(days_ago(130), days_ago(39)),
        observations=(
            "Two of the 25 sampled logins authenticated with a password only : a legacy VPN profile kept "
            "for the metering contractor bypasses the MFA policy."
        ),
        evidence=[(
            "vpn-login-sample.csv",
            b"login_id,user,profile,second_factor\n10442,ext.metering,legacy-contractor,none\n10517,ext.metering,legacy-contractor,none\n",
            "The two non-compliant logins of the sample",
        )],
    )
    finding_mfa = run_mfa_fail.raise_finding(
        elise, FindingType.MINOR_NON_CONFORMITY,
        recommendation="Remove the legacy contractor VPN profile and enforce MFA on every profile.",
    )

    ctl_pam = ctl_set(
        "A.8.2", name="Privileged access management for OT administrators",
        description="<p>Administrator sessions on the supervision servers go through the PAM bastion : vaulted credentials, recorded sessions, approval for vendors.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.PREVENTIVE,
        automation=ControlAutomation.SEMI_AUTOMATED, owner=thomas, implemented=days_ago(40),
        scopes=[scope_group, scope_ot], tags=[tag_scada, tag_critical],
        risks=[r_scada], plans=[tp_segmentation], pacs=[pacs_pam], assets=[sa_scada, sa_historian],
        objectives=[obj_mfa, obj_scada],
    )
    t_pam = ctl_test(
        ctl_pam, "Monthly privileged session review", method=ControlTestMethod.INSPECTION,
        frequency=1, tester=thomas, activated=days_ago(38),
        objective="Operating effectiveness : every privileged session was approved and recorded.",
        procedure="Reconcile the bastion session log of the month with the approved change tickets.",
        criteria="Every session matches an approved ticket and has a recording.",
    )
    ctl_run(t_pam, thomas, days_ago(29), RunResult.PASS, reviewer=elise,
            sample="All 57 privileged sessions of the month.", period=(days_ago(59), days_ago(30)))
    # The run of this month waits for its reviewer (kanban : To review).
    run_pam_review = ctl_run(t_pam, thomas, days_ago(2), RunResult.PASS,
                             sample="All 61 privileged sessions of the month.", period=(days_ago(28), days_ago(3)))

    # --- Operations ---------------------------------------------------------
    ctl_ir = ctl_set(
        "A.5.24", name="Incident response plan exercised every year",
        description="<p>The incident response plan is exercised once a year in a tabletop with IT, OT, legal and communication.</p>",
        theme=ControlTheme.ORGANIZATIONAL, nature=ControlNature.CORRECTIVE,
        automation=ControlAutomation.MANUAL, owner=elise, implemented=years_ago(2),
        tags=[tag_nis2], requirements=[nis2_reqs["NIS2-21.b"]], risks=[r_ransomware],
        policies=[proc_ir],
    )
    t_ir = ctl_test(
        ctl_ir, "Annual tabletop exercise", method=ControlTestMethod.OBSERVATION,
        frequency=12, tester=elise, activated=years_ago(1),
        objective="Design and operation : the plan holds against a realistic scenario.",
        procedure="Run a four-hour ransomware tabletop, time each decision and compare it with the plan.",
        criteria="Every role knew its next step; the 24-hour NIS2 early warning was drafted in time.",
    )
    # Partial, validated, and no finding raised yet (dashboard : awaiting a finding).
    ctl_run(
        t_ir, elise, days_ago(45), RunResult.PARTIAL, reviewer=amelia,
        sample="Ransomware on the historian, 14 participants.",
        observations="The NIS2 early warning was drafted 5 hours late : the legal on-call contact was out of date.",
        evidence=[(
            "tabletop-timeline.txt",
            b"T+00:00 detection\nT+00:40 crisis cell\nT+29:10 NIS2 early warning drafted (target T+24:00)\n",
            "Exercise timeline kept by the facilitator",
        )],
    )

    ctl_continuity = ctl_set(
        "A.5.30", name="Disaster recovery of the plant historian",
        description="<p>A warm standby of the plant historian in the second datacenter, with a recovery time objective of 8 hours.</p>",
        theme=ControlTheme.ORGANIZATIONAL, nature=ControlNature.CORRECTIVE,
        automation=ControlAutomation.MANUAL, owner=thomas, planned=True,
        scopes=[scope_ot], tags=[tag_scada], risks=[r_historian], assets=[sa_historian],
        objectives=[obj_scada],
    )
    ctl_test(
        ctl_continuity, "Annual historian failover test", method=ControlTestMethod.REPERFORMANCE,
        frequency=12, tester=thomas, activated=TODAY, activate=False,
        objective="Operating effectiveness : the standby takes over within the RTO.",
        procedure="Fail the primary historian over to the standby during a maintenance window.",
        criteria="Standby serves the supervision within 8 hours with less than 15 minutes of data lost.",
    )

    ctl_phishing = ctl_set(
        "A.6.3", name="Monthly phishing simulation campaign",
        description="<p>A monthly simulated phishing campaign for all staff, with a short training module for those who click.</p>",
        theme=ControlTheme.PEOPLE, nature=ControlNature.PREVENTIVE,
        automation=ControlAutomation.AUTOMATED, owner=ines, implemented=months_ago(14),
        risks=[r_phishing], objectives=[obj_phishing], policies=[pol_isms],
    )
    t_phishing = ctl_test(
        ctl_phishing, "Monthly phishing click rate", method=ControlTestMethod.AUTOMATED,
        frequency=1, tester=ines, activated=months_ago(6),
        objective="Operating effectiveness : the click rate stays under the objective.",
        procedure="Read the click and report rates of the month off the simulation platform.",
        criteria="Click rate below 5% and report rate above 30%.",
    )
    ctl_run(t_phishing, ines, days_ago(52), RunResult.PASS, reviewer=elise, sample="All 380 mailboxes.")
    # Due again within the reminder window (kanban : To do).
    ctl_run(t_phishing, ines, days_ago(24), RunResult.PASS, reviewer=elise, sample="All 384 mailboxes.")

    ctl_badge = ctl_set(
        "A.7.2", name="Badge access control at the Lyon datacenter",
        description="<p>Datacenter rooms open only with a personal badge and PIN; visitors are escorted and logged.</p>",
        theme=ControlTheme.PHYSICAL, nature=ControlNature.PREVENTIVE,
        automation=ControlAutomation.AUTOMATED, owner=david, implemented=years_ago(3),
        scopes=[scope_group, scope_it], risks=[r_insider], assets=[sa_backup, sa_siem],
    )
    t_badge = ctl_test(
        ctl_badge, "Semi-annual badge log review", method=ControlTestMethod.INSPECTION,
        frequency=6, tester=marc, activated=years_ago(1),
        objective="Operating effectiveness : only authorised people entered the rooms.",
        procedure="Compare six months of badge events with the access authorisation list.",
        criteria="No entry by a person without a current authorisation.",
    )
    # Last validated run over six months ago : the test is overdue.
    ctl_run(t_badge, marc, days_ago(205), RunResult.PASS, reviewer=david,
            sample="11 204 badge events over six months.", period=(days_ago(390), days_ago(206)))
    ControlTest.objects.filter(pk=t_badge.pk).update(last_reminded_at=NOW - timedelta(days=3))

    ctl_edr = ctl_set(
        "A.8.7", name="EDR on every workstation and server",
        description="<p>The EDR agent runs on every corporate laptop and Windows server; alerts go to the SOC.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.DETECTIVE,
        automation=ControlAutomation.AUTOMATED, owner=marc, implemented=months_ago(11),
        risks=[r_ransomware], assets=[sa_laptops], objectives=[obj_edr],
    )
    t_edr = ctl_test(
        ctl_edr, "Quarterly EDR coverage report", method=ControlTestMethod.AUTOMATED,
        frequency=3, tester=marc, activated=months_ago(9),
        objective="Operating effectiveness : the agent is present and reporting everywhere.",
        procedure="Reconcile the EDR console inventory with the CMDB laptop and server list.",
        criteria="Coverage above 98%; no machine silent for more than 7 days.",
    )
    ctl_run(t_edr, marc, days_ago(30), RunResult.PASS, reviewer=julien,
            sample="642 managed endpoints.")
    # A second test whose run was withdrawn : the export was later found incomplete.
    t_edr_design = ctl_test(
        ctl_edr, "Annual EDR policy design review", method=ControlTestMethod.INQUIRY,
        frequency=12, tester=julien, activated=months_ago(5),
        objective="Design : the EDR policy blocks the techniques of the threat model.",
        procedure="Walk through the EDR prevention policy with the SOC against the MITRE techniques retained in the EBIOS study.",
        criteria="Every retained technique is prevented or detected.",
    )
    run_edr_withdrawn = ctl_run(t_edr_design, julien, days_ago(60), RunResult.PASS, reviewer=marc,
                                sample="Prevention policy v14.")
    run_edr_withdrawn.transition_to(
        RUN_WITHDRAWN, elise, comment="The policy export reviewed was from the test tenant, not production.",
        enforce_permission=False,
    )
    replay_event(run_edr_withdrawn, RUN_WITHDRAWN, at(days_ago(55)))
    ControlTest.objects.filter(pk=t_edr_design.pk).update(first_due_date=days_ahead(30))
    t_edr_design.refresh_from_db()
    t_edr_design.recompute_next_due_date()

    ctl_vuln = ctl_set(
        "A.8.8", name="Monthly vulnerability scanning and patching",
        description="<p>Internet-facing and internal systems are scanned every month; critical fixes are deployed within 15 days.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.CORRECTIVE,
        automation=ControlAutomation.SEMI_AUTOMATED, owner=marc, implemented=months_ago(18),
        risks=[r_breach], plans=[tp_portal], assets=[sa_portal, sa_erp], policies=[pol_ops],
    )
    t_vuln = ctl_test(
        ctl_vuln, "Patch SLA compliance check", method=ControlTestMethod.REPERFORMANCE,
        frequency=1, tester=julien, activated=months_ago(4),
        objective="Operating effectiveness : critical vulnerabilities are fixed within 15 days.",
        procedure="Take the critical findings of the previous scan and check their closure date.",
        criteria="Every critical finding fixed within 15 days, or covered by an approved exception.",
    )
    ctl_run(t_vuln, julien, days_ago(27), RunResult.PASS, reviewer=marc, sample="31 critical findings.")
    # This month's run is still being recorded (kanban : In progress).
    ctl_run(t_vuln, julien, days_ago(1), RunResult.PARTIAL, submit=False,
            sample="28 critical findings.", observations="Three portal findings still open after 15 days.")

    ctl_backup = ctl_set(
        "A.8.13", name="Immutable off-site backups with restoration tests",
        description="<p>Critical systems are backed up daily to the immutable vault; a restoration is tested every quarter.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.CORRECTIVE,
        automation=ControlAutomation.AUTOMATED, owner=marc, implemented=months_ago(7),
        tags=[tag_nis2], requirements=[nis2_reqs["NIS2-21.c"]], risks=[r_ransomware],
        plans=[tp_backup], assets=[sa_backup, sa_erp, sa_historian], objectives=[obj_iso],
        policies=[proc_backup],
    )
    t_backup = ctl_test(
        ctl_backup, "Quarterly restoration test", method=ControlTestMethod.REPERFORMANCE,
        frequency=3, tester=marc, activated=months_ago(6),
        objective="Operating effectiveness : a critical system can be restored from the vault.",
        procedure="Restore the ERP database of a random day from the vault to the recovery environment and check its integrity.",
        criteria="Restored within 4 hours; checksums match; application starts.",
    )
    ctl_run(
        t_backup, marc, days_ago(34), RunResult.PASS, reviewer=elise,
        sample="ERP database of a random day of the quarter.", period=(days_ago(124), days_ago(35)),
        evidence=[
            ("restore-test-erp.csv", b"step,started,finished,status\nfetch,09:02,09:41,ok\nrestore,09:41,11:58,ok\nchecksum,11:58,12:06,ok\n",
             "Restoration log"),
            ("restore-checksums.txt", b"erp_prod.bak  sha256 9f2c...e41a  match\n", "Checksum comparison"),
        ],
    )

    ctl_logging = ctl_set(
        "A.8.15", name="Centralised logging in the SOC SIEM",
        description="<p>Security logs of the critical systems are forwarded to the SIEM and kept for 12 months.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.DETECTIVE,
        automation=ControlAutomation.AUTOMATED, owner=elise, implemented=months_ago(13),
        risks=[r_mssp], plans=[tp_mssp], assets=[sa_siem, sa_ad, sa_vpn],
    )
    t_logging = ctl_test(
        ctl_logging, "Semi-annual log source coverage review", method=ControlTestMethod.INSPECTION,
        frequency=6, tester=elise, activated=months_ago(12),
        objective="Design : every critical system sends its security logs.",
        procedure="Compare the SIEM log sources with the list of critical support assets.",
        criteria="Every critical asset has an active log source received within the last 24 hours.",
    )
    # Due within the reminder window for Elise (kanban : To do).
    ctl_run(t_logging, elise, days_ago(175), RunResult.PASS, reviewer=david, sample="38 log sources.")

    ctl_monitoring = ctl_set(
        "A.8.16", name="24/7 security monitoring of OT networks",
        description="<p>The MSSP extends its round-the-clock monitoring to the plant networks once the contract uplift is signed.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.DETECTIVE,
        automation=ControlAutomation.SEMI_AUTOMATED, owner=elise, planned=True,
        scopes=[scope_group, scope_ot], tags=[tag_scada], risks=[r_mssp, r_scada], plans=[tp_mssp],
        assets=[sa_scada, sa_siem],
    )

    ctl_firewall = ctl_set(
        "A.8.20", name="Perimeter firewall rule review",
        description="<p>Every firewall rule has an owner and a justification, and is reviewed twice a year.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.PREVENTIVE,
        automation=ControlAutomation.MANUAL, owner=marc, implemented=years_ago(2),
        risks=[r_ddos, r_vpn], assets=[sa_wan, sa_vpn],
    )
    t_firewall = ctl_test(
        ctl_firewall, "Semi-annual firewall rule review", method=ControlTestMethod.INSPECTION,
        frequency=6, tester=thomas, activated=years_ago(1),
        objective="Operating effectiveness : no rule without an owner and a justification.",
        procedure="Export the perimeter rule base and check owner, justification and last hit of each rule.",
        criteria="No rule without owner; unused rules older than 90 days removed.",
    )
    ctl_run(t_firewall, thomas, days_ago(80), RunResult.PASS, reviewer=marc, sample="214 perimeter rules.")

    ctl_segmentation = ctl_set(
        "A.8.22", name="IT/OT network segmentation",
        description="<p>Zones and conduits per IEC 62443 between office IT, plant supervision and turbine networks.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.PREVENTIVE,
        automation=ControlAutomation.AUTOMATED, owner=thomas, planned=True,
        scopes=[scope_ot], tags=[tag_scada, tag_critical],
        risks=[r_scada, r_ransomware], plans=[tp_segmentation], pacs=[pacs_segmentation],
        assets=[sa_plc, sa_scada, sa_wan], objectives=[obj_scada],
    )

    # A.8.24 stays proposed : the cryptography standard is still a draft. It is
    # left as "create controls from requirements" made it, apart from its owner
    # and its description : its theme, its nature and its automation are for
    # somebody to choose, and its page says so.
    ctl_crypto = ctl_by_req["A.8.24"]
    ctl_crypto.owner = julien
    ctl_crypto.description = "<p>Approved algorithms, key lengths and key custody, once the standard is approved.</p>"
    ctl_crypto.save()
    ctl_crypto.policies.set([std_crypto])

    # --- A retired control, still visible where it was linked (RG-CTL-03) --
    ctl_legacy = Control.objects.create(
        name="IP allow-list on the legacy metering gateway",
        description="<p>Only the metering contractor's addresses could reach the legacy gateway.</p>",
        theme=ControlTheme.TECHNOLOGICAL, nature=ControlNature.PREVENTIVE,
        automation=ControlAutomation.MANUAL, owner=marc, implemented_on=years_ago(4),
        created_by=marc,
    )
    ctl_legacy.scopes.set([scope_group])
    ctl_legacy.requirements.set([iso_reqs["A.8.20"]])
    ctl_legacy.support_assets.set([sa_metering])
    ctl_legacy.transition_to(CONTROL_IMPLEMENTED, elise, enforce_permission=False)
    t_legacy = ctl_test(
        ctl_legacy, "Annual allow-list review", method=ControlTestMethod.INSPECTION,
        frequency=12, tester=marc, activated=years_ago(3),
        objective="Operating effectiveness : the allow-list matches the contract.",
        procedure="Compare the gateway allow-list with the contractor's declared addresses.",
        criteria="No address outside the contract.",
    )
    ctl_legacy.transition_to(
        CONTROL_RETIRED, elise, comment="Superseded by the MFA control once the gateway moved behind the VPN.",
        enforce_permission=False,
    )
    replay_event(ctl_legacy, CONTROL_RETIRED, at(days_ago(90)))
    t_legacy.refresh_from_db()
    assert t_legacy.workflow_state != TEST_ACTIVE  # retired with its control

    ctl_mfa.refresh_from_db()
    assert ctl_mfa.effectiveness == ControlEffectiveness.NOT_EFFECTIVE and finding_mfa.control_test_run_id == run_mfa_fail.pk
    assert ControlTest.objects.get(pk=t_badge.pk).is_overdue
    assert run_pam_review.workflow_state == RUN_IN_REVIEW

    for name, source in [
        ("Control effectiveness rate", "control_effectiveness_rate"),
        ("Control tests overdue", "control_tests_overdue"),
    ]:
        fmt, unit = ("number", "%") if source == "control_effectiveness_rate" else ("number", "")
        ind = Indicator.objects.create(
            name=name, indicator_type="organizational", collection_method="internal",
            format=fmt, unit=unit, is_internal=True, internal_source=source,
            review_frequency="monthly", first_review_date=TODAY + timedelta(days=12),
            status="active", owner=elise, **approved(elise),
        )
        ind.scopes.set([scope_group])
        ind.record_measurement(ind.compute_internal_value(), recorded_by=elise)

    # ============================================================ training
    # Module 9 : the Voltara training catalogue, the competencies its roles
    # and groups must hold, and the campaigns that delivered them. Two closed
    # campaigns replayed onto their own calendar (one awareness round whose
    # completions are now expiring, one incident handling webinar whose
    # completions have expired), three running ones (the new awareness round
    # recorded by the trainer, a phishing simulation imported from the
    # simulation tool's CSV, a charter reading self-attested) and a draft
    # NIS2 session for the executive committee. Every step goes through
    # `transition_to(..., enforce_permission=False)` (the seed's system path).
    _phase("Training...")
    from training.constants import (
        CAMPAIGN_CLOSED as TRN_CLOSED,
        CAMPAIGN_RUNNING as TRN_RUNNING,
        CATALOGUE_ACTIVE,
        CourseType,
        Delivery,
        EnrolmentChannel,
        EnrolmentStatus,
    )
    from training.models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment
    from training.services import import_completions

    def mk_course(title, course_type, delivery, owner, *, minutes, validity, description,
                  provider="", supplier=None, pass_mark=None, self_attest=False, reqs=(), policies=(),
                  active=True):
        course = TrainingCourse.objects.create(
            title=title, course_type=course_type, delivery=delivery, owner=owner, created_by=owner,
            duration_minutes=minutes, validity_months=validity, description=description,
            provider=provider, provider_supplier=supplier, pass_mark=pass_mark,
            allows_self_attestation=self_attest,
        )
        course.scopes.set([scope_group])
        course.requirements.set(reqs)
        course.policies.set(policies)
        if active:
            course.transition_to(CATALOGUE_ACTIVE, elise, enforce_permission=False)
        return course

    crs_awareness = mk_course(
        "Annual security awareness", CourseType.AWARENESS, Delivery.ELEARNING, elise,
        minutes=45, validity=12, pass_mark=80, provider="Security team",
        description="Phishing, passwords, reporting a security event, the acceptable use charter. "
                    "A short quiz closes the module.",
        reqs=[iso_reqs["A.6.3"], nis2_reqs["NIS2-21.g"]], policies=[pol_isms, charter],
    )
    crs_phishing = mk_course(
        "Phishing simulation", CourseType.PHISHING_SIMULATION, Delivery.SIMULATION, julien,
        minutes=5, validity=6, supplier=sup_sentinel,
        description="A simulated phishing email sent to every employee; reporting it to the SOC counts "
                    "as a pass, clicking the link as a fail.",
        reqs=[iso_reqs["A.6.3"]],
    )
    crs_incident = mk_course(
        "Incident handling", CourseType.TECHNICAL, Delivery.WEBINAR, marc,
        minutes=120, validity=12, provider="Security team",
        description="Qualify a security event, open an incident file, contain, notify within the NIS2 "
                    "deadlines and run the post-incident review.",
        reqs=[iso_reqs["A.5.24"], iso_reqs["A.5.26"], nis2_reqs["NIS2-21.b"]], policies=[proc_ir],
    )
    crs_nis2 = mk_course(
        "NIS2 training for the management body", CourseType.REGULATORY, Delivery.CLASSROOM, elise,
        minutes=240, validity=24, provider="Lyon cyber law firm",
        description="The obligations NIS2 places on the management body : approving the risk-management "
                    "measures, overseeing them, and the personal liability that follows.",
        reqs=[nis2_reqs["NIS2-20.1"], nis2_reqs["NIS2-20.2"]],
    )
    crs_charter = mk_course(
        "Acceptable use charter reading", CourseType.ONBOARDING, Delivery.READING, ines,
        minutes=10, validity=12, self_attest=True,
        description="Read the acceptable use charter and confirm it.",
        policies=[charter],
    )
    crs_privileged = mk_course(
        "Privileged access administration", CourseType.TECHNICAL, Delivery.CLASSROOM, marc,
        minutes=300, validity=24, provider="Security team",
        description="The bastion, the vault break-glass procedure and the monthly review of privileged "
                    "accounts, for the administrators of the corporate and industrial systems.",
        reqs=[iso_reqs["A.8.2"]], policies=[pol_access],
    )
    mk_course(
        "OT security for plant operators", CourseType.TECHNICAL, Delivery.CLASSROOM, thomas,
        minutes=180, validity=24, provider="Security team",
        description="Being written : removable media, remote maintenance and the SCADA network rules.",
        active=False,
    )

    def mk_competency(name, owner, *, description, roles=(), groups=(), courses=(), active=True):
        competency = Competency.objects.create(name=name, owner=owner, created_by=owner, description=description)
        competency.scopes.set([scope_group])
        competency.required_for_roles.set(roles)
        competency.required_for_groups.set(groups)
        competency.satisfied_by.set(courses)
        if active:
            competency.transition_to(CATALOGUE_ACTIVE, elise, enforce_permission=False)
        return competency

    mk_competency(
        "Security awareness", elise,
        description="Recognise a phishing attempt, protect one's credentials and report a security event.",
        roles=[role_ciso, role_dpo, role_bcm], groups=[contributors], courses=[crs_awareness],
    )
    mk_competency(
        "Incident handling", marc,
        description="Run the incident response procedure from qualification to the post-incident review.",
        roles=[role_irl, role_soc], courses=[crs_incident],
    )
    mk_competency(
        "Cybersecurity governance (NIS2)", elise,
        description="Approve and oversee the cybersecurity risk-management measures (NIS2 article 20).",
        roles=[role_ciso, role_bcm, role_dpo], courses=[crs_nis2],
    )
    # Being defined : no role or group is named yet, so it stays a draft.
    mk_competency(
        "Privileged access administration", marc,
        description="Administer the corporate and industrial systems through the bastion and the vault.",
        courses=[crs_privileged], active=False,
    )

    def mk_campaign(name, course, *, due, users=(), groups=(), roles=(), message="", trainer=None, **extra):
        campaign = TrainingCampaign.objects.create(
            name=name, course=course, due_date=due, message=message, trainer=trainer,
            created_by=course.owner, **extra,
        )
        campaign.scopes.set([scope_group])
        campaign.audience_users.set(users)
        campaign.audience_groups.set(groups)
        campaign.audience_roles.set(roles)
        return campaign

    def replay_campaign(campaign, launched, due, closed=None):
        """Move a campaign and its rows onto their own calendar."""
        TrainingCampaign.objects.filter(pk=campaign.pk).update(
            launched_at=at(launched), due_date=due, closed_at=at(closed) if closed else None,
        )
        TrainingEnrolment.objects.filter(campaign=campaign).update(requested_at=at(launched))
        replay_event(campaign, TRN_RUNNING, at(launched))
        if closed:
            replay_event(campaign, TRN_CLOSED, at(closed))

    # --- Closed : last year's awareness round, now expiring ----------------
    camp_aw_prev = mk_campaign(
        "Security awareness 2025 : all staff", crs_awareness, due=days_ahead(30),
        users=[elise, david, amelia, sofia], groups=[contributors], trainer=elise,
        message="The yearly awareness module, about 45 minutes.",
    )
    camp_aw_prev.transition_to(TRN_RUNNING, elise, enforce_permission=False)
    for person, score in [(elise, 95), (david, 88), (thomas, 84), (ines, 90), (sofia, 60)]:
        camp_aw_prev.enrolments.get(user=person).complete(elise, TODAY, score, EnrolmentChannel.TRAINER)
    camp_aw_prev.enrolments.get(user=amelia).excuse(elise, "On secondment to the regulator for the year.")
    camp_aw_prev.transition_to(TRN_CLOSED, elise, enforce_permission=False)
    # Completed eleven months ago : valid for one more month (expiring).
    TrainingEnrolment.objects.filter(campaign=camp_aw_prev, completed_on__isnull=False).update(
        completed_on=months_ago(11), recorded_at=at(months_ago(11)),
    )
    replay_campaign(camp_aw_prev, months_ago(11) - timedelta(days=10), months_ago(11) + timedelta(days=20),
                    closed=months_ago(10))

    # --- Closed : the incident handling webinar, now expired ---------------
    camp_ir_prev = mk_campaign(
        "Incident handling webinar 2024", crs_incident, due=days_ahead(30),
        users=[thomas], roles=[role_irl], trainer=marc,
        session_date=at(TODAY + timedelta(days=1), hour=14), session_end=at(TODAY + timedelta(days=1), hour=16),
        location="Teams meeting",
    )
    camp_ir_prev.transition_to(TRN_RUNNING, marc, enforce_permission=False)
    for person in (marc, thomas):
        camp_ir_prev.enrolments.get(user=person).complete(marc, TODAY, None, EnrolmentChannel.TRAINER)
    camp_ir_prev.transition_to(TRN_CLOSED, marc, enforce_permission=False)
    TrainingEnrolment.objects.filter(campaign=camp_ir_prev).update(
        completed_on=months_ago(14), recorded_at=at(months_ago(14)),
    )
    TrainingCampaign.objects.filter(pk=camp_ir_prev.pk).update(
        session_date=at(months_ago(14), hour=14), session_end=at(months_ago(14), hour=16),
    )
    replay_campaign(camp_ir_prev, months_ago(14) - timedelta(days=14), months_ago(14) + timedelta(days=7),
                    closed=months_ago(13))

    # --- Running : this year's awareness round, recorded by the trainer ----
    camp_aw = mk_campaign(
        "Security awareness 2026 : all staff", crs_awareness, due=days_ahead(20),
        users=[elise, david, amelia, sofia], groups=[contributors], trainer=elise,
        message="The yearly awareness module, about 45 minutes. Please complete it before the due date.",
    )
    camp_aw.transition_to(TRN_RUNNING, elise, enforce_permission=False)
    camp_aw.enrolments.get(user=marc).complete(elise, days_ago(3), 92, EnrolmentChannel.TRAINER)
    camp_aw.enrolments.get(user=sofia).complete(elise, days_ago(2), 85, EnrolmentChannel.API)
    reminded_trn = camp_aw.enrolments.get(user=julien)
    reminded_trn.last_reminded_at = NOW - timedelta(days=1)
    reminded_trn.save()
    replay_campaign(camp_aw, days_ago(10), days_ahead(20))

    # --- Running : the phishing simulation, imported from the tool ---------
    camp_phish = mk_campaign(
        "Phishing simulation : autumn round", crs_phishing, due=days_ahead(6),
        groups=[contributors], trainer=julien,
        message="A simulated phishing email will reach you this month. Report it to the SOC.",
    )
    camp_phish.transition_to(TRN_RUNNING, julien, enforce_permission=False)
    simulation_export = (
        "email,completed_on,score,result\n"
        f"{marc.email},{days_ago(4).isoformat()},100,completed\n"
        f"{thomas.email},{days_ago(4).isoformat()},100,completed\n"
        f"{ines.email},{days_ago(3).isoformat()},0,failed\n"
        f"former.contractor@voltara.example,{days_ago(3).isoformat()},100,completed\n"
    )
    report = import_completions(
        camp_phish, julien, simulation_export, file_name="sentinel-phishing-autumn.csv", dry_run=False,
    )
    assert report.applied == 3, report.as_dict()
    replay_campaign(camp_phish, days_ago(12), days_ahead(6))

    # --- Running : the charter reading, self-attested -----------------------
    camp_charter_read = mk_campaign(
        "Acceptable use charter : newcomers", crs_charter, due=days_ahead(14),
        users=[julien, sofia], trainer=ines,
        message="Read the acceptable use charter and confirm it on My trainings.",
    )
    camp_charter_read.transition_to(TRN_RUNNING, ines, enforce_permission=False)
    camp_charter_read.enrolments.get(user=julien).self_attest(julien)
    replay_campaign(camp_charter_read, days_ago(5), days_ahead(14))

    # --- Draft : the NIS2 session for the executive committee ---------------
    mk_campaign(
        "NIS2 training : executive committee", crs_nis2, due=days_ahead(30),
        roles=[role_ciso, role_bcm, role_dpo], trainer=elise,
        session_date=at(TODAY + timedelta(days=25), hour=9), session_end=at(TODAY + timedelta(days=25), hour=13),
        location="Lyon head office, Rhône meeting room",
        message="A half-day session with our counsel on the duties NIS2 places on the management body.",
    )
    assert EnrolmentStatus.PENDING in {e.status for e in camp_aw.enrolments.all()}

    # --- Predefined indicators fed by the training records ------------------
    for name, source in [
        ("Training completion rate", "training_completion_rate"),
        ("Competency coverage", "competency_coverage"),
    ]:
        ind = Indicator.objects.create(
            name=name, indicator_type="organizational", collection_method="internal",
            format="number", unit="%", is_internal=True, internal_source=source,
            review_frequency="monthly", first_review_date=TODAY + timedelta(days=15),
            status="active", owner=elise, **approved(elise),
        )
        ind.scopes.set([scope_group])
        ind.record_measurement(ind.compute_internal_value(), recorded_by=elise)

    # ============================================================ continuity
    # Module 10 : two business impact analyses (last year's, superseded by this
    # year's), a draft one for the OT perimeter, two active plans (one whose
    # steps miss the recovery time objective, one whose exercise is overdue),
    # a draft plan, a partial exercise with its finding, a planned exercise and
    # an activation on the portal incident, stood down with its log.
    _phase("Business continuity : impact analyses, plans, exercises, activations...")
    from continuity.constants import (
        BIA_IN_REVIEW,
        BIA_SUPERSEDED,
        BIA_VALIDATED,
        EXERCISE_CONDUCTED,
        EXERCISE_VALIDATED,
        PLAN_ACTIVE,
        PLAN_IN_REVIEW,
        ExerciseOutcome,
        ExerciseType,
        PlanType,
    )
    from continuity.models import (
        ActivationLogEntry,
        BiaEntry,
        BusinessImpactAnalysis,
        ContinuityExercise,
        ContinuityPlan,
        PlanActivation,
        RecoveryStep,
    )
    from continuity.services import activate_plan, add_log_entry, stand_down
    from documents.models.policy import add_months

    def mk_analysis(name, owner, scopes, description, entries):
        analysis = BusinessImpactAnalysis.objects.create(
            name=name, owner=owner, description=description, created_by=owner,
        )
        analysis.scopes.set(scopes)
        for order, spec in enumerate(entries):
            spec = dict(spec)
            links = {key: spec.pop(key, []) for key in ("support_assets", "suppliers", "sites")}
            entry = BiaEntry(analysis=analysis, order=order, **spec)
            entry.full_clean()
            entry.save()
            for key, values in links.items():
                getattr(entry, key).set(values)
        return analysis

    def validate_analysis(analysis, when):
        analysis.transition_to(BIA_IN_REVIEW, david, enforce_permission=False)
        replay_event(analysis, BIA_IN_REVIEW, when - timedelta(days=6))
        analysis.transition_to(BIA_VALIDATED, elise, enforce_permission=False)
        replay_event(analysis, BIA_VALIDATED, when)
        BusinessImpactAnalysis.objects.filter(pk=analysis.pk).update(validated_at=when)

    # Scores per window (4 h, 24 h, 72 h, 1 week, 1 month), never decreasing.
    bia_2025 = mk_analysis(
        "Group business impact analysis 2025", david, [scope_group],
        "<p>First group-wide analysis, run with the activity owners in the autumn workshops.</p>",
        [
            dict(activity=act_generation, impacts={"financial": [2, 3, 4, 4, 4], "operational": [3, 4, 4, 4, 4]},
                 mtd_hours=Decimal("4"), rto_hours=Decimal("4"), rpo_hours=Decimal("1")),
            dict(activity=act_billing, impacts={"financial": [1, 1, 2, 3, 4], "reputational": [1, 2, 2, 3, 3]},
                 mtd_hours=Decimal("168"), rto_hours=Decimal("72"), rpo_hours=Decimal("24")),
        ],
    )
    validate_analysis(bia_2025, at(days_ago(400)))

    bia_2026 = mk_analysis(
        "Group business impact analysis 2026", david, [scope_group],
        "<p>Yearly review of the 2025 analysis, extended to trading and to the customer data.</p>",
        [
            dict(activity=act_generation,
                 impacts={"financial": [2, 3, 4, 4, 4], "operational": [3, 4, 4, 4, 4],
                          "legal": [1, 2, 3, 3, 3], "safety": [1, 2, 3, 3, 3]},
                 mtd_hours=Decimal("4"), rto_hours=Decimal("2"), rpo_hours=Decimal("1"),
                 minimum_service_level="Hydro output under manual control from the station.",
                 peak_periods="Winter evenings, when the grid operator calls on the reserve.",
                 support_assets=[sa_scada, sa_historian, sa_plc], suppliers=[sup_turbintech],
                 sites=[site_hydro, site_wind]),
            dict(activity=act_trading,
                 impacts={"financial": [2, 3, 4, 4, 4], "legal": [1, 2, 2, 3, 3]},
                 mtd_hours=Decimal("24"), rto_hours=Decimal("8"), rpo_hours=Decimal("1"),
                 minimum_service_level="Day-ahead nominations sent before the 11:00 gate closure.",
                 support_assets=[sa_erp], suppliers=[sup_cloudnord], sites=[site_hq]),
            dict(activity=act_billing,
                 impacts={"financial": [1, 1, 2, 3, 4], "reputational": [1, 2, 3, 3, 3]},
                 mtd_hours=Decimal("72"), rto_hours=Decimal("48"), rpo_hours=Decimal("24"),
                 minimum_service_level="Invoices for the business customers, the others deferred.",
                 peak_periods="Quarterly invoicing run, first week of the quarter.",
                 support_assets=[sa_erp, sa_portal], suppliers=[sup_paycore], sites=[site_hq]),
            dict(essential_asset=ea_custdata,
                 impacts={"legal": [2, 2, 3, 3, 4], "reputational": [1, 2, 3, 4, 4]},
                 mtd_hours=Decimal("72"), rto_hours=Decimal("24"), rpo_hours=Decimal("4"),
                 support_assets=[sa_portal, sa_backup], suppliers=[sup_cloudnord], sites=[site_dc]),
        ],
    )
    validate_analysis(bia_2026, at(days_ago(120)))
    bia_2025.refresh_from_db()
    assert bia_2025.workflow_state == BIA_SUPERSEDED and bia_2025.superseded_by_id == bia_2026.pk
    replay_event(bia_2025, BIA_SUPERSEDED, at(days_ago(120)))

    bia_ot = mk_analysis(
        "OT perimeter impact analysis", thomas, [scope_ot],
        "<p>Started with the plant managers; the recovery objectives of maintenance are still to agree.</p>",
        [
            dict(activity=act_maintenance, impacts={"operational": [1, 2, 3, 3, 4], "safety": [1, 1, 2, 3, 3]},
                 mtd_hours=Decimal("72"), sites=[site_wind, site_hydro]),
        ],
    )

    def mk_plan(name, plan_type, owner, *, strategy="", criteria="", frequency=12, coverage=None, steps=()):
        plan = ContinuityPlan.objects.create(
            name=name, plan_type=plan_type, owner=owner, strategy=strategy, activation_criteria=criteria,
            exercise_frequency_months=frequency, created_by=owner,
        )
        plan.scopes.set([scope_group])
        for key, values in (coverage or {}).items():
            getattr(plan, key).set(values)
        for order, (title, role, minutes, description) in enumerate(steps):
            RecoveryStep.objects.create(
                plan=plan, order=order, title=title, owner_role=role, target_minutes=minutes,
                description=description,
            )
        return plan

    def approve_plan(plan, when):
        plan.transition_to(PLAN_IN_REVIEW, plan.owner, enforce_permission=False)
        replay_event(plan, PLAN_IN_REVIEW, when - timedelta(days=5))
        plan.transition_to(PLAN_ACTIVE, elise, enforce_permission=False)
        replay_event(plan, PLAN_ACTIVE, when)
        # Never exercised : the first exercise is due one period after approval.
        ContinuityPlan.objects.filter(pk=plan.pk).update(
            approved_at=when, next_exercise_due=add_months(when.date(), plan.exercise_frequency_months),
        )
        plan.refresh_from_db()

    # The SCADA plan brings generation back in three hours, one more than the
    # two-hour objective of the 2026 analysis : its page and the dashboard say so.
    plan_scada = mk_plan(
        "SCADA disaster recovery plan", PlanType.DISASTER_RECOVERY, david,
        strategy="<p>Supervision moves to the backup control room of the hydro station; the SCADA "
                 "servers are rebuilt from the immutable backup of the night.</p>",
        criteria="<p>Supervision lost on more than one plant for over thirty minutes, or a "
                 "destructive attack confirmed on the SCADA network.</p>",
        coverage={
            "activities": [act_generation], "essential_assets": [ea_control, ea_telemetry],
            "support_assets": [sa_scada, sa_historian, sa_plc], "sites": [site_hydro, site_wind],
            "requirements": [iso_reqs["A.5.29"], iso_reqs["A.5.30"]],
        },
        steps=[
            ("Convene the crisis cell", role_bcm, 15, "Call the on-call director and open the crisis bridge."),
            ("Switch supervision to the backup control room", role_irl, 60,
             "Hand the plants over to the hydro station operators."),
            ("Restore the SCADA servers from the immutable backup", role_irl, 150,
             "Rebuild from the last verified backup, then reconnect the plants one by one."),
            ("Confirm telemetry back to normal", role_bcm, 180,
             "Check the historian receives every plant before standing the crisis cell down."),
        ],
    )
    approve_plan(plan_scada, at(days_ago(260)))

    ex_scada = ContinuityExercise.objects.create(
        plan=plan_scada, name="Restore of the SCADA servers on the test bench",
        exercise_type=ExerciseType.TECHNICAL_RECOVERY, scheduled_on=days_ago(200), facilitator=marc,
        scenario="<p>Destructive malware on the supervision servers; the night backup is the only copy left.</p>",
        objectives="<p>Restore the SCADA servers within the 150 minutes of step 3.</p>",
        created_by=david,
    )
    ex_scada.participants.set([david, thomas, julien])
    ex_scada.conducted_on = days_ago(200)
    ex_scada.outcome = ExerciseOutcome.PARTIAL
    ex_scada.achieved_recovery_minutes = 210
    ex_scada.lessons_learned = (
        "<p>The restore took 210 minutes : the backup catalogue had to be rebuilt by hand and two "
        "PLC drivers were missing from the image.</p>"
    )
    ex_scada.save()
    ex_scada.transition_to(EXERCISE_CONDUCTED, marc, enforce_permission=False)
    replay_event(ex_scada, EXERCISE_CONDUCTED, at(days_ago(199)))
    ex_scada.transition_to(EXERCISE_VALIDATED, elise, enforce_permission=False)
    replay_event(ex_scada, EXERCISE_VALIDATED, at(days_ago(195)))
    ContinuityExercise.objects.filter(pk=ex_scada.pk).update(validated_at=at(days_ago(195)))
    finding_scada = ex_scada.raise_finding(
        elise, "minor_nc", recommendation="Keep the backup catalogue and the PLC drivers inside the immutable backup.",
    )
    plan_scada.refresh_from_db()
    assert plan_scada.rto_not_met and plan_scada.last_exercised_on == days_ago(200)

    ex_failover = ContinuityExercise.objects.create(
        plan=plan_scada, name="Failover to the backup control room",
        exercise_type=ExerciseType.SIMULATION, scheduled_on=days_ahead(45), facilitator=david,
        scenario="<p>Loss of the Lyon supervision room during the winter peak.</p>",
        objectives="<p>Hand every plant over to the hydro station within an hour.</p>",
        created_by=david,
    )
    ex_failover.participants.set([thomas, marc])

    # The billing plan was approved over a year ago and never exercised.
    plan_billing = mk_plan(
        "Customer billing continuity plan", PlanType.BUSINESS_CONTINUITY, ines,
        strategy="<p>Business customers are invoiced from the ERP export; the others wait for the portal.</p>",
        criteria="<p>Portal or invoicing run unavailable for more than one working day.</p>",
        coverage={
            "activities": [act_billing], "essential_assets": [ea_billing, ea_custdata],
            "support_assets": [sa_erp, sa_portal], "sites": [site_hq],
            "requirements": [iso_reqs["A.5.29"]],
        },
        steps=[
            ("Take the customer portal offline", role_irl, 30, "Put the maintenance page up and warn the call centre."),
            ("Invoice the business customers from the ERP export", role_bcm, 480,
             "Run the export, check it with finance, send the invoices by email."),
        ],
    )
    approve_plan(plan_billing, at(days_ago(385)))
    assert plan_billing.is_exercise_overdue

    plan_crisis = mk_plan(
        "Group crisis management plan", PlanType.CRISIS_MANAGEMENT, elise,
        strategy="<p>Who decides, who speaks, and where the crisis cell meets.</p>",
    )

    # The portal incident activated the billing plan for a day.
    activation = activate_plan(
        plan_billing, ines,
        "Portal taken offline while the invoice endpoint is fixed : billing runs from the ERP.",
        incident=inc_portal,
    )
    billing_steps = list(plan_billing.steps.order_by("order"))
    act_start = inc1_awareness + timedelta(hours=1)
    log_offline = add_log_entry(activation, marc, "", step=billing_steps[0])
    log_note = add_log_entry(activation, ines, "Finance agreed to send the business invoices by email today.")
    log_export = add_log_entry(activation, ines, "", step=billing_steps[1])
    PlanActivation.objects.filter(pk=activation.pk).update(activated_at=act_start)
    ActivationLogEntry.objects.filter(activation=activation, kind="activated").update(logged_at=act_start)
    for entry, minutes in ((log_offline, 25), (log_note, 90), (log_export, 420)):
        ActivationLogEntry.objects.filter(pk=entry.pk).update(logged_at=act_start + timedelta(minutes=minutes))
    activation.refresh_from_db()
    stand_down(activation, ines, "Portal fixed and back online; the deferred invoices are sent.")
    stood_down = act_start + timedelta(hours=26)
    PlanActivation.objects.filter(pk=activation.pk).update(stood_down_at=stood_down)
    ActivationLogEntry.objects.filter(activation=activation, kind="stood_down").update(logged_at=stood_down)
    replay_event(activation, "active", act_start)
    replay_event(activation, "stood_down", stood_down)
    activation.refresh_from_db()
    assert activation.achieved_recovery_minutes == 420

    for name, source in [
        ("Continuity plans exercised on time", "plans_exercised_on_time"),
        ("Critical activities covered by a plan", "critical_activities_covered"),
    ]:
        ind = Indicator.objects.create(
            name=name, indicator_type="organizational", collection_method="internal",
            format="number", unit="%", is_internal=True, internal_source=source,
            review_frequency="quarterly", first_review_date=TODAY + timedelta(days=30),
            status="active", owner=david, **approved(elise),
        )
        ind.scopes.set([scope_group])
        ind.record_measurement(ind.compute_internal_value(), recorded_by=david)

    # ============================================================ bulk volume
    # Generate 50+ items per category (where it makes sense) on top of the
    # curated narrative, wiring foreign keys to the objects created above so the
    # whole app is populated with realistic, varied data.
    _phase("Bulk volume (50+ per category)...")
    import unicodedata

    def _email(first, last, i):
        base = f"{first}.{last}".lower().replace(" ", "").replace("'", "")
        base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()
        base = "".join(ch for ch in base if ch.isalnum() or ch == ".")
        return f"{base or 'user'}.{i}@voltara.example"

    scope_pool = [scope_group, scope_it, scope_ot, scope_cust, scope_rnd]

    # --- users -----------------------------------------------------------
    grp_contrib = Group.objects.get(name="Contributeur")
    grp_aud = Group.objects.get(name="Auditeur")
    grp_read = Group.objects.get(name="Lecteur") if Group.objects.filter(name="Lecteur").exists() else grp_contrib
    bulk_users = []
    for i, u in enumerate(BULK["users"]):
        usr = mk_user(_email(u["first"], u["last"], i), u["first"], u["last"],
                      u["job_title"], u["department"])
        bulk_users.append(usr)
        dept = (u.get("department") or "").lower()
        if "audit" in dept:
            grp_aud.users.add(usr)
        elif any(k in dept for k in ("security", "legal", "it", "ot", "compliance", "privacy")):
            grp_contrib.users.add(usr)
        else:
            grp_read.users.add(usr)
    all_users = [elise, david, marc, amelia, thomas, ines, julien, sofia] + bulk_users

    def pick_user():
        return RNG.choice(all_users)

    # --- roles -----------------------------------------------------------
    seen_roles = set(Role.objects.values_list("name", flat=True))
    for r in BULK["roles"]:
        if r["name"] in seen_roles:
            continue
        seen_roles.add(r["name"])
        role = Role.objects.create(
            name=r["name"],
            type="governance" if r.get("governance") else RNG.choice(["operational", "support", "control"]),
            status="active", **approved(elise),
        )
        role.scopes.set([RNG.choice(scope_pool)])
        role.assigned_users.set(RNG.sample(all_users, k=RNG.randint(1, 3)))

    # --- issues ----------------------------------------------------------
    ISSUE_INT_CATS = ["strategic", "organizational", "human_resources", "technical", "financial", "cultural"]
    ISSUE_EXT_CATS = ["political", "economic", "social", "technological", "legal", "environmental", "competitive", "regulatory"]
    IMPACTS = ["low", "medium", "high", "critical"]
    for it in BULK["issues"]:
        internal = it.get("internal")
        iss = Issue.objects.create(
            name=it["name"], type="internal" if internal else "external",
            category=RNG.choice(ISSUE_INT_CATS if internal else ISSUE_EXT_CATS), description=it.get("description", ""),
            impact_level=RNG.choice(IMPACTS), trend=RNG.choice(["improving", "stable", "degrading"]),
            status=RNG.choice(["identified", "active", "monitored", "closed"]), **approved(elise),
        )
        iss.scopes.set([RNG.choice(scope_pool)])

    # --- stakeholders ----------------------------------------------------
    SH_INT = ["executive_management", "employees", "auditors", "shareholders"]
    SH_EXT = ["customers", "suppliers", "partners", "regulators", "insurers", "public", "competitors", "unions", "other"]
    INF = ["low", "medium", "high"]
    for s in BULK["stakeholders"]:
        internal = s.get("internal")
        sh = Stakeholder.objects.create(
            name=s["name"], type="internal" if internal else "external",
            category=RNG.choice(SH_INT if internal else SH_EXT), description=s.get("description", ""),
            influence_level=RNG.choice(INF), interest_level=RNG.choice(INF),
            status="active", **approved(elise),
        )
        sh.scopes.set([RNG.choice(scope_pool)])

    # --- objectives ------------------------------------------------------
    OBJ_CATS = ["confidentiality", "integrity", "availability", "compliance", "operational", "strategic"]
    OBJ_TYPES = ["security", "compliance", "business", "other"]
    OBJ_FREQ = ["monthly", "quarterly", "semi_annual", "annual"]
    OBJ_STATUS = ["draft", "active", "active", "achieved", "not_achieved"]
    for o in BULK["objectives"]:
        o_status = RNG.choice(OBJ_STATUS)
        prog = 100 if o_status == "achieved" else RNG.randint(5, 95)
        obj = Objective.objects.create(
            name=o["name"], category=RNG.choice(OBJ_CATS), type=RNG.choice(OBJ_TYPES),
            description=o.get("description", ""), owner=pick_user(), status=o_status,
            target_value="100", current_value=str(prog), unit=(o.get("unit") or "%")[:20],
            measurement_frequency=RNG.choice(OBJ_FREQ), progress_percentage=prog,
            target_date=TODAY + timedelta(days=RNG.randint(30, 420)), **approved(elise),
        )
        obj.scopes.set([RNG.choice(scope_pool)])

    # --- activities ------------------------------------------------------
    for a in BULK["activities"]:
        act = Activity.objects.create(
            name=a["name"], type=RNG.choice(["core_business", "support", "management"]),
            criticality=RNG.choice(["low", "medium", "high", "critical"]),
            description=a.get("description", ""), owner=pick_user(), status="active", **approved(elise),
        )
        act.scopes.set([RNG.choice(scope_pool)])

    # --- essential assets ------------------------------------------------
    EA_INFO_CATS = ["strategic_data", "operational_data", "personal_data", "financial_data",
                    "technical_data", "legal_data", "research_data", "commercial_data"]
    EA_PROC_CATS = ["core_process", "support_process", "management_process"]
    bulk_essential = []
    for e in BULK["essential_assets"]:
        info = e.get("information")
        pd = bool(e.get("personal_data"))
        ea = EssentialAsset.objects.create(
            name=e["name"], type="information" if info else "business_process",
            category=RNG.choice(EA_INFO_CATS if info else EA_PROC_CATS),
            description=e.get("description", ""), owner=pick_user(),
            confidentiality_level=RNG.randint(1, 4), integrity_level=RNG.randint(1, 4),
            availability_level=RNG.randint(1, 4),
            data_classification=RNG.choice(["internal", "confidential", "restricted"]),
            personal_data=pd, personal_data_categories=(["identity", "contact"] if pd else []),
            status="active", **approved(elise),
        )
        ea.scopes.set([RNG.choice(scope_pool)])
        if pd:
            ea.tags.add(tag_gdpr)
        bulk_essential.append(ea)

    # --- support assets --------------------------------------------------
    KIND_CATS = {
        "hardware": ["server", "workstation", "laptop", "network_equipment", "storage", "iot_device"],
        "software": ["operating_system", "database", "application", "middleware", "security_tool", "saas_application"],
        "network": ["lan", "wan", "vpn", "firewall_zone", "dmz", "internet_link"],
    }
    bulk_support = []
    for s in BULK["support_assets"]:
        kind = s.get("kind") if s.get("kind") in KIND_CATS else "software"
        sa = SupportAsset.objects.create(
            name=s["name"], type=kind, category=RNG.choice(KIND_CATS[kind]),
            description=s.get("description", ""), owner=pick_user(), environment="production",
            exposure_level="internet_facing" if s.get("internet_facing") else RNG.choice(["internal", "exposed"]),
            status="active", **approved(elise),
        )
        sa.scopes.set([RNG.choice(scope_pool)])
        bulk_support.append(sa)

    all_essential = essential_assets + bulk_essential
    all_support = support_assets + bulk_support

    # A few dependencies so the bulk assets feed the dependency graph / SPOF.
    DEP_TYPES = ["runs_on", "stored_in", "transmitted_by", "managed_by", "protected_by"]
    for ea in bulk_essential:
        for sa in RNG.sample(all_support, k=RNG.randint(1, 3)):
            spof = RNG.random() < 0.18
            AssetDependency.objects.create(
                essential_asset=ea, support_asset=sa, dependency_type=RNG.choice(DEP_TYPES),
                criticality=RNG.choice(["low", "medium", "high", "critical"]),
                redundancy_level="none" if spof else RNG.choice(["partial", "full"]),
                is_single_point_of_failure=spof,
                created_by=julien,
            )

    # --- suppliers -------------------------------------------------------
    TYPE_MAP = {"cloud": st_cloud, "mssp": st_mssp, "industrial": st_industrial,
                "saas": st_saas, "facility": st_facility}
    SR_TITLES = ["ISO/IEC 27001 certificate", "SOC 2 Type II report", "GDPR data processing agreement",
                 "Security questionnaire", "Penetration test report", "EU data residency confirmation"]
    bulk_suppliers = []
    for s in BULK["suppliers"]:
        start = years_ago(4.5) + timedelta(days=RNG.randint(0, 1000))
        s_country = s.get("country", "France")
        s_address, s_lat, s_lon = supplier_location(s_country)
        sup = Supplier.objects.create(
            name=s["name"], type=TYPE_MAP.get(s.get("type_key"), st_saas),
            criticality=s.get("criticality", "medium"), description=s.get("description", ""),
            country=s_country, address=s_address, latitude=s_lat, longitude=s_lon,
            owner=pick_user(),
            contract_start_date=start, contract_end_date=start + timedelta(days=RNG.randint(365, 1460)),
            status="active", **approved(elise),
        )
        sup.scopes.set([scope_group])
        sup.tags.set([tag_thirdparty])
        bulk_suppliers.append(sup)
        for title in RNG.sample(SR_TITLES, k=RNG.randint(1, 3)):
            SupplierRequirement.objects.create(
                supplier=sup, title=title,
                compliance_status=RNG.choice(["not_assessed", "compliant", "compliant",
                                              "partially_compliant", "non_compliant"]),
            )
    # Wire a few supplier dependencies onto bulk support assets.
    for sa in RNG.sample(bulk_support, k=min(20, len(bulk_support))):
        SupplierDependency.objects.create(
            support_asset=sa, supplier=RNG.choice(bulk_suppliers + all_suppliers),
            dependency_type=RNG.choice(["provides", "hosts", "manages", "maintains", "supports", "licenses"]),
            criticality=RNG.choice(["low", "medium", "high", "critical"]),
            redundancy_level=RNG.choice(["none", "partial", "full"]),
            created_by=julien,
        )

    # --- threats ---------------------------------------------------------
    TH_TYPE_BY_ORIGIN = {"human_external": "deliberate", "human_internal": "accidental",
                         "technical": "other", "natural": "environmental"}
    TH_CATS = ["malware", "social_engineering", "unauthorized_access", "denial_of_service", "data_breach",
               "physical_attack", "espionage", "fraud", "sabotage", "human_error", "system_failure",
               "network_failure", "power_failure", "natural_disaster", "fire", "water_damage", "theft",
               "supply_chain", "insider_threat", "ransomware", "apt"]
    bulk_threats = []
    for t in BULK["threats"]:
        origin = t.get("origin") if t.get("origin") in TH_TYPE_BY_ORIGIN else "human_external"
        th = Threat.objects.create(
            name=t["name"], type=TH_TYPE_BY_ORIGIN[origin], description=t.get("description", ""),
            origin=origin, category=RNG.choice(TH_CATS), typical_likelihood=RNG.randint(1, 5),
            status="active", **approved(elise),
        )
        th.scopes.set([scope_group])
        bulk_threats.append(th)

    # --- vulnerabilities -------------------------------------------------
    V_CATS = ["configuration_weakness", "missing_patch", "design_flaw", "coding_error", "weak_authentication",
              "insufficient_logging", "lack_of_encryption", "physical_vulnerability", "organizational_weakness",
              "human_factor", "obsolescence", "insufficient_backup", "network_exposure", "third_party_dependency"]
    bulk_vulns = []
    for v in BULK["vulnerabilities"]:
        vv = Vulnerability.objects.create(
            name=v["name"], description=v.get("description", ""), category=RNG.choice(V_CATS),
            severity=v.get("severity", "medium"),
            status=RNG.choice(["identified", "confirmed", "confirmed", "mitigated", "accepted"]),
            remediation_guidance="Apply the vendor fix or a documented compensating control.",
            affected_asset_types=["server", "network_equipment"],
            created_by=julien,
        )
        vv.scopes.set([scope_group])
        vv.affected_assets.set(RNG.sample(all_support, k=RNG.randint(1, 2)))
        bulk_vulns.append(vv)

    # --- risks (+ treatment plans / acceptances / iso27005 analyses) -----
    DECISIONS = ["mitigate", "mitigate", "mitigate", "accept", "transfer", "avoid"]
    PRIOS = ["low", "medium", "high", "critical"]
    R_STATUS = ["identified", "analyzed", "evaluated", "treatment_planned",
                "treatment_in_progress", "treated", "monitoring"]
    bulk_risks = []
    for r in BULK["risks"]:
        il = RNG.randint(2, 5)
        ii = RNG.randint(2, 5)
        cl = max(1, il - RNG.randint(0, 1))
        ci = max(1, ii - RNG.randint(0, 1))
        rl = max(1, cl - RNG.randint(0, 2))
        ri = max(1, ci - RNG.randint(0, 1))
        decision = RNG.choice(DECISIONS)
        status_value = "accepted" if decision == "accept" else RNG.choice(R_STATUS)
        risk = mk_risk(
            r["name"], r.get("description", ""), il, ii, cl, ci, rl, ri, decision,
            RNG.choice(PRIOS), status_value, pick_user(),
            c=bool(r.get("c")), i=bool(r.get("i")), a=bool(r.get("a")),
            source=RNG.choice(["manual", "iso27005_analysis"]),
        )
        risk.affected_essential_assets.set(RNG.sample(all_essential, k=RNG.randint(1, 2)))
        risk.affected_support_assets.set(RNG.sample(all_support, k=RNG.randint(1, 2)))
        bulk_risks.append((risk, decision, rl, ri))

    for idx, (risk, decision, rl, ri) in enumerate(bulk_risks):
        if decision == "mitigate" and idx % 2 == 0:
            tp_status = RNG.choice(["planned", "in_progress", "in_progress", "completed", "overdue"])
            tp_done = tp_status == "completed"
            tp = RiskTreatmentPlan.objects.create(
                risk=risk, name=f"Treatment plan : {risk.name[:60]}",
                description="Mitigation measures to bring the residual risk within appetite.",
                treatment_type="mitigate", expected_residual_likelihood=rl, expected_residual_impact=ri,
                cost_estimate=Decimal(str(RNG.choice([15000, 25000, 40000, 60000, 90000]))),
                owner=risk.risk_owner, start_date=TODAY - timedelta(days=RNG.randint(30, 120)),
                target_date=(TODAY - timedelta(days=RNG.randint(1, 30)) if tp_status == "overdue"
                             else TODAY + timedelta(days=RNG.randint(30, 300))),
                progress_percentage=100 if tp_done else RNG.randint(0, 95),
                status=tp_status,
                completion_date=TODAY - timedelta(days=RNG.randint(1, 30)) if tp_done else None,
                created_by=risk.risk_owner,
            )
            for order in range(1, RNG.randint(2, 4)):
                st_val = RNG.choice(["planned", "in_progress", "completed"])
                TreatmentAction.objects.create(
                    treatment_plan=tp, description=f"Implementation step {order}", owner=risk.risk_owner,
                    target_date=TODAY + timedelta(days=30 * order), status=st_val, order=order,
                    completion_date=TODAY - timedelta(days=RNG.randint(1, 30)) if st_val == "completed" else None,
                )
        elif decision == "accept":
            ra_expired = RNG.choice([False, False, True])
            RiskAcceptance.objects.create(
                risk=risk, accepted_by=elise,
                justification="Residual risk is within the corporate appetite; further treatment is disproportionate this cycle.",
                conditions="Reviewed at the next risk committee.",
                valid_until=(TODAY - timedelta(days=RNG.randint(1, 60)) if ra_expired
                             else TODAY + timedelta(days=RNG.randint(90, 540))),
                review_date=(TODAY - timedelta(days=RNG.randint(1, 30)) if ra_expired
                             else TODAY + timedelta(days=RNG.randint(60, 300))),
                status="expired" if ra_expired else "active", created_by=risk.risk_owner,
            )

    # ISO 27005 analyses linking bulk threats + vulnerabilities to ~25 risks.
    for risk, _d, _rl, _ri in bulk_risks[:25]:
        an = ISO27005Risk.objects.create(
            assessment=assessment, threat=RNG.choice(bulk_threats),
            vulnerability=RNG.choice(bulk_vulns),
            threat_likelihood=RNG.randint(2, 5), vulnerability_exposure=RNG.randint(2, 5),
            impact_confidentiality=RNG.randint(1, 5), impact_integrity=RNG.randint(1, 5),
            impact_availability=RNG.randint(1, 5),
            existing_controls="Baseline controls in place; monitored by the SOC.",
            risk=risk, created_by=julien,
        )
        an.affected_support_assets.set(list(risk.affected_support_assets.all()))

    # --- action plans ----------------------------------------------------
    AP_PRIO = ["low", "medium", "high", "critical"]
    AP_STATUS = ["new", "to_define", "to_validate", "to_implement", "to_implement", "validated", "closed"]
    all_reqs = list(iso_reqs.values()) + list(nis2_reqs.values()) + list(vsb_reqs.values())
    for a in BULK["action_plans"]:
        ap_status = RNG.choice(AP_STATUS)
        ap_closed = ap_status == "closed"
        ap = ComplianceActionPlan.objects.create(
            name=a["name"], description=a.get("remediation", ""), gap_description=a.get("gap", ""),
            remediation_plan=a.get("remediation", ""), priority=RNG.choice(AP_PRIO),
            owner=pick_user(), created_by=elise,
            start_date=TODAY - timedelta(days=RNG.randint(30, 150)),
            target_date=TODAY + timedelta(days=RNG.randint(30, 320)),
            progress_percentage=100 if ap_closed else RNG.randint(0, 95), status=ap_status,
            completion_date=TODAY - timedelta(days=RNG.randint(1, 30)) if ap_closed else None,
        )
        ap.scopes.set([RNG.choice(scope_pool)])
        if RNG.random() < 0.5:
            ap.requirements.set(RNG.sample(all_reqs, k=RNG.randint(1, 2)))

    # --- indicators ------------------------------------------------------
    for ind_data in BULK["indicators"]:
        technical = ind_data.get("technical")
        above = RNG.random() < 0.5
        threshold = RNG.randint(5, 95)
        ind = Indicator.objects.create(
            name=ind_data["name"], description=ind_data.get("description", ""),
            indicator_type="technical" if technical else "organizational",
            collection_method="manual", format="number", unit=(ind_data.get("unit") or "%")[:20],
            review_frequency="monthly", first_review_date=TODAY + timedelta(days=19),
            critical_threshold_operator="above" if above else "below",
            critical_threshold_value=str(threshold),
            critical_threshold_max=float(threshold) if above else None,
            critical_threshold_min=float(threshold) if not above else None,
            status="active", owner=pick_user(), **approved(elise),
        )
        ind.scopes.set([RNG.choice(scope_pool)])
        val = float(RNG.randint(10, 100))
        for offset in [300, 270, 240, 210, 180, 150, 120, 90, 60, 30]:
            val = max(0.0, min(100.0, val + RNG.uniform(-8, 8)))
            IndicatorMeasurement.objects.create(
                indicator=ind, value=str(round(val, 1)),
                recorded_at=NOW - timedelta(days=offset), recorded_by=elise,
            )
        ind.record_measurement(str(round(max(0.0, min(100.0, val + RNG.uniform(-5, 5))), 1)), recorded_by=elise)

    # --- SWOT analyses (complete) ----------------------------------------
    for sw in BULK["swots"]:
        swa = SwotAnalysis.objects.create(
            name=sw["name"], description="Strategic SWOT analysis for the Voltara ISMS.",
            analysis_date=TODAY - timedelta(days=RNG.randint(10, 220)),
            review_date=TODAY + timedelta(days=RNG.randint(180, 420)),
            validated_by=elise, validated_at=NOW, **approved(elise),
        )
        swa.scopes.set([RNG.choice(scope_pool)])
        for order, item in enumerate(sw.get("items", []), 1):
            SwotItem.objects.create(
                swot_analysis=swa, quadrant=item["quadrant"], description=item["description"],
                impact_level=item.get("impact", "medium"), order=order,
            )
        for order, stg in enumerate(sw.get("strategies", []), 1):
            SwotStrategy.objects.create(
                swot_analysis=swa, quadrant=stg["quadrant"], description=stg["description"], order=order,
            )

    # --- findings on every completed/in-progress audit -------------------
    STATUS_TO_FINDING = {
        "major_non_conformity": "major_nc", "minor_non_conformity": "minor_nc",
        "observation": "observation", "improvement_opportunity": "improvement", "strength": "strength",
    }
    for asm in [asm_gdpr, asm_nis2, asm_vsb]:
        for res in asm.results.select_related("requirement"):
            ft = STATUS_TO_FINDING.get(res.compliance_status)
            if not ft:
                continue
            num = res.requirement.requirement_number
            f = Finding.objects.create(
                assessment=asm, finding_type=ft, assessor=asm.assessor or elise, created_by=elise,
                description=res.finding or f"{num} - {res.get_compliance_status_display()} identified during the assessment.",
                recommendation="Define and track a corrective action to close the gap.",
                evidence="Audit interviews and document sampling.",
                workflow_state="validated",
            )
            f.requirements.set([res.requirement])

    # ------------------------------------------------------------ housekeeping
    _phase("SPOF detection and notifications...")
    SpofDetector().apply()

    from django.contrib.contenttypes.models import ContentType
    Notification.objects.create(
        recipient=elise, actor=marc, notification_type="lifecycle_submitted",
        title='Scope "R&D Innovation Lab" is pending validation',
        message="Marc Lefevre submitted the scope R&D Innovation Lab for validation.",
        target_content_type=ContentType.objects.get(app_label="context", model="scope"),
        target_object_id=str(scope_rnd.pk),
        target_url=f"/context/scopes/{scope_rnd.pk}/",
    )
    Notification.objects.create(
        recipient=elise, actor=julien, notification_type="lifecycle_submitted",
        title='Threat "AI-assisted social engineering" is pending validation',
        message="Julien Petit submitted a new threat for validation.",
        target_content_type=ContentType.objects.get(app_label="risks", model="threat"),
        target_object_id="",
        target_url="/risks/threats/",
    )

    # ----------------------------------------------------------- trust center
    _phase("Trust Center...")
    # A simple Voltara mark (lightning bolt) as an SVG data URI, used as the
    # public hero logo and the favicon.
    voltara_logo = "data:image/svg+xml," + quote(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>"
        "<rect width='64' height='64' rx='14' fill='#0E9F6E'/>"
        "<path d='M35 7 L17 36 H29 L26 57 L47 27 H34 Z' fill='#ffffff'/>"
        "</svg>"
    )
    cs.logo = voltara_logo
    cs.logo_64 = voltara_logo
    cs.logo_128 = voltara_logo
    cs.save()

    tc = TrustCenterSettings.get()
    tc.is_published = True
    tc.headline = "Security and compliance at Voltara Energy"
    tc.intro = (
        "<p>At <strong>Voltara Energy</strong> we operate critical renewable "
        "energy infrastructure, and we hold our security and privacy practices "
        "to a high standard.</p>"
        "<p>This Trust Center summarizes our certifications, the subprocessors we "
        "rely on, and the controls that protect customer and operational data. "
        "For anything not published here, <em>reach out to our security team</em>.</p>"
    )
    tc.contact_email = "security@voltara.example"
    tc.show_compliance_percentages = True
    tc.theme_accent = "#0E9F6E"
    tc.custom_css = (
        "/* Voltara Energy - Trust Center theme */\n"
        ":root {\n"
        "  --accent: #0E9F6E;\n"
        "  --accent-soft: #E6FBF3;\n"
        "  --accent-glow: rgba(14, 159, 110, .18);\n"
        "  --bg: #F4FBF8;\n"
        "}\n"
        '[data-bs-theme="dark"] {\n'
        "  --accent: #2BD4A0;\n"
        "  --accent-soft: rgba(43, 212, 160, .14);\n"
        "  --accent-glow: rgba(43, 212, 160, .22);\n"
        "  --bg: #0A0F0D;\n"
        "  --surface: #0F1714;\n"
        "}\n"
        ".tc-hero {\n"
        "  background:\n"
        "    radial-gradient(120% 120% at 85% -10%, rgba(163, 230, 53, .30) 0%, transparent 55%),\n"
        "    linear-gradient(135deg, #064E3B 0%, #047857 60%, #0F766E 100%);\n"
        "}\n"
        ".tc-section h2 { display: inline-block; padding-bottom: .35rem; border-bottom: 3px solid var(--accent); }\n"
        ".tc-card:hover { border-color: var(--accent); box-shadow: 0 12px 30px var(--accent-glow); }\n"
        ".tc-footer { border-top: 2px solid var(--accent); }\n"
    )
    tc.save()

    def tc_pub(**kwargs):
        return dict(created_by=elise, workflow_state=PublicationState.PUBLISHED, **kwargs)

    TrustCenterCertification.objects.create(
        framework=fw_iso, public_label="ISO/IEC 27001:2022",
        public_description="<p>Our ISMS is certified against ISO/IEC 27001, covering the full Annex A control set.</p>",
        show_percentage=True, display_order=1, **tc_pub(),
    )
    TrustCenterCertification.objects.create(
        framework=fw_nis2, public_label="NIS2 Directive",
        public_description="<p>As an operator of essential services, we align with the EU NIS2 cybersecurity measures.</p>",
        show_percentage=True, display_order=2, **tc_pub(),
    )
    TrustCenterCertification.objects.create(
        framework=fw_gdpr, public_label="GDPR",
        public_description="<p>Personal data is processed in line with the EU General Data Protection Regulation.</p>",
        show_percentage=True, display_order=3, **tc_pub(),
    )

    TrustCenterSubprocessor.objects.create(
        supplier=sup_cloudnord, public_name="CloudNord",
        purpose="Cloud hosting and colocation for production workloads",
        public_country="France", public_website="https://cloudnord.example",
        display_order=1, **tc_pub(),
    )
    TrustCenterSubprocessor.objects.create(
        supplier=sup_sentinel, public_name="SentinelWatch",
        purpose="24/7 managed security operations (SOC / SIEM)",
        public_country="France", public_website="https://sentinelwatch.example",
        display_order=2, **tc_pub(),
    )
    TrustCenterSubprocessor.objects.create(
        supplier=sup_paycore, public_name="PayCore",
        purpose="Payment processing for customer invoicing",
        public_country="Netherlands", public_website="https://paycore.example",
        display_order=3, **tc_pub(),
    )
    TrustCenterSubprocessor.objects.create(
        supplier=sup_hrline, public_name="HRline",
        purpose="Human resources information system",
        public_country="France", display_order=4, **tc_pub(),
    )

    TrustCenterMeasure.objects.create(
        title="Security governance and ISMS", category="organizational",
        icon="bi-diagram-3",
        description="<p>An ISO 27001-aligned ISMS led by an appointed CISO and DPO, with annual internal audits and management reviews.</p>",
        display_order=1, **tc_pub(),
    )
    TrustCenterMeasure.objects.create(
        title="Vendor risk management", category="organizational",
        icon="bi-shield-check",
        description="<p>Every critical supplier is assessed against security requirements before and during the engagement.</p>",
        display_order=2, **tc_pub(),
    )
    TrustCenterMeasure.objects.create(
        title="Encryption in transit and at rest", category="technical",
        icon="bi-lock",
        description="<p>Customer and operational data is encrypted with industry-standard algorithms, in transit and at rest.</p>",
        display_order=3, **tc_pub(),
    )
    TrustCenterMeasure.objects.create(
        title="24/7 monitoring and detection", category="technical",
        icon="bi-activity",
        description="<p>A managed SOC operates our SIEM around the clock to detect and respond to threats.</p>",
        display_order=4, **tc_pub(),
    )
    TrustCenterMeasure.objects.create(
        title="Secure data centers", category="physical",
        icon="bi-hdd-rack",
        description="<p>Production runs in ISO 27001-certified EU data centers with strict physical access controls.</p>",
        display_order=5, **tc_pub(),
    )

    demo_pdf = b"%PDF-1.4\n% Voltara Energy - Trust Center demo document.\n"
    TrustCenterDocument.objects.create(
        title="Information security overview", access=DocumentAccess.PUBLIC,
        description="<p>A high-level summary of our security program.</p>",
        file_content=demo_pdf, file_name="voltara-security-overview.pdf",
        content_type="application/pdf", display_order=1, **tc_pub(),
    )
    TrustCenterDocument.objects.create(
        title="Data processing addendum (template)", access=DocumentAccess.PUBLIC,
        description="<p>Our standard DPA template for customers and partners.</p>",
        file_content=b"PK\x03\x04 Voltara DPA template (demo).",
        file_name="voltara-dpa-template.docx",
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        display_order=2, **tc_pub(),
    )
    doc_soc2 = TrustCenterDocument.objects.create(
        title="SOC 2 Type II report", access=DocumentAccess.GATED, requires_nda=True,
        description="<p>Available on request after acceptance of our NDA.</p>",
        file_content=demo_pdf, file_name="voltara-soc2-type-ii.pdf",
        content_type="application/pdf", display_order=3, **tc_pub(),
    )
    TrustCenterDocument.objects.create(
        title="Penetration test executive summary", access=DocumentAccess.GATED,
        requires_nda=True,
        description="<p>Latest third-party penetration test summary, available on request.</p>",
        file_content=demo_pdf, file_name="voltara-pentest-summary.pdf",
        content_type="application/pdf", display_order=4, **tc_pub(),
    )

    # The information security policy, served from its version in force
    # (RG-DOC-21) : publishing 2.2 later replaces the download with no edit here.
    tc_policy_doc = TrustCenterDocument(
        title="Information security policy", access=DocumentAccess.PUBLIC,
        description="<p>Our top-level information security policy, always in its current version.</p>",
        policy=pol_isms, display_order=5, created_by=elise,
    )
    tc_policy_doc.full_clean()
    tc_policy_doc.save()
    put_in_force(tc_policy_doc, elise)

    # One pending access request so the curation inbox is not empty.
    DocumentRequest.objects.create(
        document=doc_soc2, email="jordan.blake@acme-corp.example",
        requester_name="Jordan Blake", company="ACME Corp",
        reason="Vendor due diligence for an upcoming contract.",
        nda_accepted=True, nda_accepted_at=NOW,
    )

    # ─────────────────────────────────────────────── agent skills
    _phase("Agent skills...")
    # Two procedures of Voltara written for the assistants connected over MCP.
    # The supplier onboarding is validated, so the MCP server serves it beside
    # the skills Cairn ships; the escalation one is still a draft an agent does
    # not read. Neither bears the name of a shipped skill, which it would replace.
    from mcp.models import McpSkill

    onboarding_skill = McpSkill.objects.create(
        name="supplier-onboarding",
        description=(
            "Onboard a new supplier at Voltara Energy : register it, assess it against the supplier "
            "requirements and record its contract. Use it when the user asks to add, assess or "
            "contract a supplier."
        ),
        body=(
            "# Supplier onboarding at Voltara Energy\n\n"
            "1. Look for the supplier first with `list_suppliers(search=...)` : never create it twice.\n"
            "2. Create it with `create_supplier`, under the scope of the site it serves.\n"
            "3. Ask the purchasing manager for its criticality before setting it.\n"
            "4. Record its contract with `create_contract` once it is signed.\n\n"
            "A supplier with access to the OT network needs the CISO's approval : say so, do not validate it."
        ),
        created_by=elise,
    )
    put_in_force(onboarding_skill, elise, comment="Reviewed by the CISO.")
    McpSkill.objects.create(
        name="incident-escalation",
        description="Escalate a security event at Voltara Energy. Use it when an event may become an incident.",
        body="",
        created_by=elise,
    )

    # ─────────────────────────────────────────────── webhooks
    _phase("Webhooks...")
    # The security team forwards the changes of the risks and the incidents to
    # its monitoring tool; a webhook of the ticketing tool, turned off while it
    # is replaced, keeps its history. The demo instance runs with
    # WEBHOOKS_ENABLED off, so the seed itself queues nothing : the deliveries
    # below are written as the worker would have left them, one delivered, one
    # retried, one failed for good.
    from webhooks.constants import MAX_ATTEMPTS, DeliveryState, WebhookAction
    from webhooks.events import build_payload, entity_type
    from webhooks.models import Webhook, WebhookDelivery

    soc_webhook = Webhook.objects.create(
        name="Security monitoring (SOC)",
        url="https://soc.voltara-energy.example/hooks/cairn",
        modules=["risks", "incidents"],
        actions=[WebhookAction.CREATED, WebhookAction.UPDATED, WebhookAction.TRANSITIONED],
        owner=elise,
    )
    Webhook.objects.create(
        name="Ticketing tool",
        url="https://tickets.voltara-energy.example/api/cairn-events",
        modules=[],
        actions=list(WebhookAction.values),
        is_active=False,
        owner=elise,
    )
    _actor = {"id": str(elise.pk), "name": elise.display_name}
    for _record, _action, _state, _when in (
        (Risk.objects.order_by("created_at").first(), WebhookAction.UPDATED, DeliveryState.DELIVERED, 3),
        (Incident.objects.order_by("created_at").first(), WebhookAction.CREATED, DeliveryState.PENDING, 1),
        (Risk.objects.order_by("-created_at").first(), WebhookAction.UPDATED, DeliveryState.FAILED, 2),
    ):
        if _record is None:
            continue
        _namespace = entity_type(_record)
        _event = f"{_namespace}.{_action}"
        _row = WebhookDelivery(
            webhook=soc_webhook, event=_event, model_label=_record._meta.label, entity_id=str(_record.pk),
            state=_state, reach_checked=True,
        )
        _row.payload = build_payload(_row.pk, _event, _record, _namespace, _action, actor=_actor,
                                     at=NOW - timedelta(days=_when))
        if _state == DeliveryState.DELIVERED:
            _row.attempts, _row.last_status_code, _row.delivered_at = 1, 200, NOW - timedelta(days=_when)
        elif _state == DeliveryState.PENDING:
            _row.attempts, _row.last_status_code = 2, 503
            _row.last_error = "The receiver answered HTTP 503."
            _row.next_attempt_at = NOW + timedelta(minutes=30)
        else:
            _row.attempts, _row.last_status_code = MAX_ATTEMPTS, None
            _row.last_error = "The receiver did not answer in time."
        _row.save()
        WebhookDelivery.objects.filter(pk=_row.pk).update(created_at=NOW - timedelta(days=_when))

    # ─────────────────────────────────────────────── generated reports
    _phase("Generated reports...")
    # Each is filed under the scopes its content was drawn from (the manager
    # does it from the sources). The files are placeholders : the register,
    # its filters and the tenancy of a report are what the demo exercises.
    from reports.constants import ReportStatus, ReportType
    from reports.models import Report

    _pdf = b"%PDF-1.4\n% Voltara Energy demo placeholder\n%%EOF\n"
    Report.objects.record(
        ines, sources=[asm_iso],
        report_type=ReportType.AUDIT_REPORT, name=f"Audit report - {asm_iso.reference} : {asm_iso.name}",
        status=ReportStatus.COMPLETED, assessment=asm_iso, file_content=_pdf, file_name="audit-report.pdf",
    )
    _soa = Report.objects.record(
        ines, sources=list(asm_iso.frameworks.all()),
        report_type=ReportType.SOA, name="Statement of Applicability - ISO 27001",
        status=ReportStatus.COMPLETED, file_content=_pdf, file_name="statement-of-applicability.pdf",
    )
    _soa.frameworks.set(asm_iso.frameworks.all())
    Report.objects.record(
        julien, sources=[assessment],
        report_type=ReportType.ISO27005_REPORT, name=f"ISO 27005 report - {assessment.reference}",
        status=ReportStatus.COMPLETED, file_content=b"PK\x03\x04 demo placeholder", file_name="iso27005-report.docx",
    )
    # The whole group : filed under no scope, read by those nothing restricts.
    Report.objects.record(
        elise,
        report_type=ReportType.MANAGEMENT_REVIEW_DOCX, name="Management review - Minutes",
        status=ReportStatus.COMPLETED, file_content=b"PK\x03\x04 demo placeholder", file_name="management-review.docx",
    )
    # One perimeter only.
    _one_scope = Scope.objects.filter(parent_scope__isnull=False).order_by("name").first()
    if _one_scope is not None:
        Report.objects.record(
            elise, scope_ids=[_one_scope.pk],
            report_type=ReportType.MANAGEMENT_REVIEW_PPTX, name=f"Management review - Presentation ({_one_scope.name})",
            status=ReportStatus.COMPLETED, file_content=b"PK\x03\x04 demo placeholder", file_name="management-review.pptx",
        )
    Report.objects.record(
        ines, sources=[asm_gdpr],
        report_type=ReportType.AUDIT_REPORT, name=f"Audit report - {asm_gdpr.reference} : {asm_gdpr.name}",
        status=ReportStatus.FAILED, assessment=asm_gdpr,
    )

    # ─────────────────────────────────────────────── lifecycle states
    _phase("Lifecycle states...")
    _spread_lifecycle_states(elise)
    _refresh_internal_indicators(elise)
    _seed_compliance_snapshots()

print("Seed completed.")
print(f"  Users: {User.objects.count()}  Scopes: {Scope.objects.count()}  Sites: {Site.objects.count()}")
print(f"  Essential assets: {EssentialAsset.objects.count()}  Support assets: {SupportAsset.objects.count()}")
print(f"  Frameworks: {Framework.objects.count()}  Requirements: {Requirement.objects.count()}")
print(f"  Risks: {Risk.objects.count()}  Treatment plans: {RiskTreatmentPlan.objects.count()}")
print(f"  Action plans: {ComplianceActionPlan.objects.count()}  Indicators: {Indicator.objects.count()}")
print(
    f"  Incidents: {Incident.objects.count()}  Security events: {SecurityEvent.objects.count()}  "
    f"Obligations: {IncidentNotification.objects.count()} ({NotificationFiling.objects.count()} filings)"
)
print(
    f"  Evidence: {IncidentEvidence.objects.count()} items, "
    f"{EvidenceCustodyEvent.objects.count()} custody events  "
    f"Reviews: {PostIncidentReview.objects.count()}  "
    f"Breaches: {PersonalDataBreach.objects.count()}"
)
print(
    f"  Documents: {Policy.objects.count()} documents, {PolicyVersion.objects.count()} versions, "
    f"{AcknowledgementCampaign.objects.count()} campaigns, "
    f"{PolicyAcknowledgement.objects.count()} acknowledgement rows"
)
print(
    f"  Training: {TrainingCourse.objects.count()} courses, {Competency.objects.count()} competencies, "
    f"{TrainingCampaign.objects.count()} campaigns, {TrainingEnrolment.objects.count()} enrolments"
)
print(
    f"  Controls: {Control.objects.count()} controls, {ControlTest.objects.count()} tests, "
    f"{ControlTestRun.objects.count()} runs, {ControlTestEvidence.objects.count()} evidence files"
)
print(
    f"  Trust Center: {TrustCenterCertification.objects.count()} certifications, "
    f"{TrustCenterSubprocessor.objects.count()} subprocessors, "
    f"{TrustCenterMeasure.objects.count()} measures, "
    f"{TrustCenterDocument.objects.count()} documents, "
    f"{DocumentRequest.objects.count()} request"
)
print(
    f"  Continuity: {BusinessImpactAnalysis.objects.count()} impact analyses, "
    f"{ContinuityPlan.objects.count()} plans, {ContinuityExercise.objects.count()} exercises, "
    f"{PlanActivation.objects.count()} activations"
)
print("Login: elise.moreau@voltara.example / " + PASSWORD)
