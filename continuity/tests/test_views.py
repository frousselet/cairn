# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The web interface of module 10 (business continuity) : pages, acts, tenancy
and the frozen records."""

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.tests.factories import GroupFactory, PermissionFactory, UserFactory
from assets.tests.factories import EssentialAssetFactory
from compliance.constants import FindingSource
from compliance.models import Finding
from context.tests.factories import ActivityFactory, RoleFactory, ScopeFactory
from continuity.constants import (
    ACTIVATION_ACTIVE,
    BIA_IN_REVIEW,
    EXERCISE_PLANNED,
    ExerciseOutcome,
    LogEntryKind,
    PlanType,
)
from continuity.models import BiaEntry, BusinessImpactAnalysis, ContinuityExercise, ContinuityPlan, PlanActivation
from continuity.services import activate_plan
from continuity.tests.factories import (
    BiaEntryFactory,
    BusinessImpactAnalysisFactory,
    ContinuityExerciseFactory,
    ContinuityPlanFactory,
    RecoveryStepFactory,
    active_plan,
    validated_analysis,
    validated_exercise,
)
from incidents.tests.factories import IncidentFactory

pytestmark = pytest.mark.django_db

HTMX_DRAWER = {"HTTP_HX_REQUEST": "true", "HTTP_HX_TARGET": "drawer-form-content"}
HTMX_TABLE = {"HTTP_HX_REQUEST": "true", "HTTP_HX_TARGET": "item-table-body"}
FEATURES = ("bia", "plan", "exercise", "activation")
ALL = tuple(f"continuity.{f}.{a}" for f in FEATURES for a in ("create", "read", "update", "delete", "approve"))


def _user(*codenames, scopes=()):
    user = UserFactory()
    group = GroupFactory()
    for codename in codenames:
        group.permissions.add(PermissionFactory(codename=codename))
    if scopes:
        group.allowed_scopes.add(*scopes)
    group.users.add(user)
    return user


def _linkable(record):
    """Put a record on a step the pickers offer (a draft is not linkable)."""
    from core.lifecycle import linkable_states

    type(record).objects.filter(pk=record.pk).update(workflow_state=sorted(linkable_states(type(record)))[0])
    return record


def _client(user):
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def admin_client():
    return _client(UserFactory(is_superuser=True))


class TestPages:
    def test_every_page_renders(self, admin_client):
        analysis = validated_analysis(entries=[{"activity": ActivityFactory(), "essential_asset": None}])
        draft = BusinessImpactAnalysisFactory()
        entry = BiaEntryFactory(analysis=draft, impacts={"financial": [1, 2, 3]})
        plan = active_plan()
        draft_plan = ContinuityPlanFactory()
        step = RecoveryStepFactory(plan=draft_plan)
        exercise = validated_exercise(plan=plan, outcome=ExerciseOutcome.PARTIAL)
        activation = activate_plan(plan, UserFactory(), "Power cut")
        urls = [
            reverse("continuity:analysis-list"),
            reverse("continuity:analysis-create"),
            reverse("continuity:analysis-detail", args=[analysis.pk]),
            reverse("continuity:analysis-detail", args=[draft.pk]),
            reverse("continuity:analysis-update", args=[draft.pk]),
            reverse("continuity:analysis-delete", args=[draft.pk]),
            reverse("continuity:entry-create", args=[draft.pk]),
            reverse("continuity:entry-update", args=[entry.pk]),
            reverse("continuity:entry-impacts", args=[entry.pk]),
            reverse("continuity:entry-delete", args=[entry.pk]),
            reverse("continuity:plan-list"),
            reverse("continuity:plan-create"),
            reverse("continuity:plan-detail", args=[plan.pk]),
            reverse("continuity:plan-detail", args=[draft_plan.pk]),
            reverse("continuity:plan-update", args=[draft_plan.pk]),
            reverse("continuity:plan-delete", args=[draft_plan.pk]),
            reverse("continuity:step-create", args=[draft_plan.pk]),
            reverse("continuity:step-update", args=[step.pk]),
            reverse("continuity:step-delete", args=[step.pk]),
            reverse("continuity:exercise-list"),
            reverse("continuity:exercise-create") + f"?plan={plan.pk}",
            reverse("continuity:exercise-detail", args=[exercise.pk]),
            reverse("continuity:exercise-raise-finding", args=[exercise.pk]),
            reverse("continuity:activation-list"),
            reverse("continuity:activation-create") + f"?plan={plan.pk}",
            reverse("continuity:activation-detail", args=[activation.pk]),
            reverse("continuity:activation-log", args=[activation.pk]),
        ]
        for url in urls:
            response = admin_client.get(url)
            assert response.status_code == 200, url
            response = admin_client.get(url, **HTMX_DRAWER)
            assert response.status_code == 200, url

    def test_list_answers_its_table_refresh(self, admin_client):
        ContinuityPlanFactory(name="Data centre recovery")
        response = admin_client.get(reverse("continuity:plan-list"), **HTMX_TABLE)
        assert response.status_code == 200
        assert b"Data centre recovery" in response.content
        assert b"<html" not in response.content

    def test_reverse_cards(self, admin_client):
        asset = EssentialAssetFactory()
        validated_analysis(entries=[{"essential_asset": asset, "mtd_hours": 48, "rto_hours": 12, "rpo_hours": 2}])
        plan = ContinuityPlanFactory(name="Billing recovery")
        plan.essential_assets.add(asset)
        response = admin_client.get(reverse("assets:essential-asset-detail", args=[asset.pk]))
        assert b"Billing recovery" in response.content
        assert b'id="continuity"' in response.content
        incident = IncidentFactory()
        response = admin_client.get(reverse("incidents:incident-detail", args=[incident.pk]))
        assert reverse("continuity:activation-create").encode() in response.content

    def test_reader_without_continuity_sees_no_card(self):
        asset = EssentialAssetFactory()
        plan = ContinuityPlanFactory()
        plan.essential_assets.add(asset)
        client = _client(_user("assets.essential_asset.read"))
        response = client.get(reverse("assets:essential-asset-detail", args=[asset.pk]))
        assert response.status_code == 200
        assert b'id="continuity"' not in response.content


class TestActs:
    def test_create_lands_on_the_record(self):
        user = _user(*ALL)
        client = _client(user)
        response = client.post(reverse("continuity:plan-create"), {
            "name": "Crisis plan", "plan_type": PlanType.CRISIS_MANAGEMENT, "owner": user.pk,
        })
        plan = ContinuityPlan.objects.get(name="Crisis plan")
        assert response.status_code == 302
        assert response.url == plan.get_absolute_url()
        response = client.post(reverse("continuity:analysis-create"), {"name": "BIA 2026", "owner": user.pk})
        assert BusinessImpactAnalysis.objects.filter(name="BIA 2026").exists()

    def test_entry_and_impact_grid(self, admin_client):
        analysis = BusinessImpactAnalysisFactory()
        activity = _linkable(ActivityFactory())
        response = admin_client.post(reverse("continuity:entry-create", args=[analysis.pk]), {
            "activity": activity.pk, "mtd_hours": "24", "rto_hours": "48", "rpo_hours": "1",
        })
        assert response.status_code == 200  # RTO above MTD is refused
        assert not BiaEntry.objects.exists()
        admin_client.post(reverse("continuity:entry-create", args=[analysis.pk]), {
            "activity": activity.pk, "mtd_hours": "24", "rto_hours": "8", "rpo_hours": "1",
        })
        entry = BiaEntry.objects.get()
        data = {f"impact_financial_{i}": str(v) for i, v in enumerate([1, 3, 2])}
        response = admin_client.post(reverse("continuity:entry-impacts", args=[entry.pk]), data)
        assert response.status_code == 200  # a decreasing series is refused
        data = {f"impact_financial_{i}": str(v) for i, v in enumerate([1, 2, 3, 4, 4])}
        response = admin_client.post(reverse("continuity:entry-impacts", args=[entry.pk]), data)
        assert response.status_code == 302
        entry.refresh_from_db()
        assert entry.impacts == {"financial": [1, 2, 3, 4, 4]}

    def test_frozen_analysis_refuses_edits(self, admin_client):
        analysis = BusinessImpactAnalysisFactory()
        entry = BiaEntryFactory(analysis=analysis)
        analysis.transition_to(BIA_IN_REVIEW, None)
        response = admin_client.post(reverse("continuity:analysis-update", args=[analysis.pk]), {"name": "Changed"})
        assert response.status_code == 200
        analysis.refresh_from_db()
        assert analysis.name != "Changed"
        response = admin_client.post(reverse("continuity:entry-update", args=[entry.pk]), {
            "essential_asset": entry.essential_asset_id, "mtd_hours": "1", "rto_hours": "1", "rpo_hours": "1",
        })
        assert response.status_code == 200
        entry.refresh_from_db()
        assert entry.mtd_hours == 24

    def test_move_step(self, admin_client):
        plan = ContinuityPlanFactory()
        first = RecoveryStepFactory(plan=plan, target_minutes=30)
        second = RecoveryStepFactory(plan=plan, target_minutes=10)
        admin_client.post(reverse("continuity:step-move", args=[second.pk, "up"]))
        first.refresh_from_db()
        second.refresh_from_db()
        assert second.order < first.order

    def test_plan_an_exercise_of_an_active_plan_only(self, admin_client):
        plan = active_plan()
        draft = ContinuityPlanFactory()
        user_data = {
            "name": "Tabletop", "exercise_type": "tabletop", "scheduled_on": timezone.localdate().isoformat(),
        }
        response = admin_client.post(reverse("continuity:exercise-create"), {**user_data, "plan": draft.pk})
        assert response.status_code == 200
        response = admin_client.post(reverse("continuity:exercise-create"), {**user_data, "plan": plan.pk})
        assert response.status_code == 302
        assert ContinuityExercise.objects.get().workflow_state == EXERCISE_PLANNED

    def test_activate_log_and_stand_down(self):
        user = _user(*ALL)
        client = _client(user)
        plan = active_plan(steps=(30, 60))
        incident = IncidentFactory()
        response = client.post(reverse("continuity:activation-create"), {
            "plan": plan.pk, "reason": "Flood in the basement", "incident": incident.pk,
        })
        activation = PlanActivation.objects.get()
        assert response.status_code == 302
        assert activation.workflow_state == ACTIVATION_ACTIVE
        assert activation.incident == incident
        step = plan.steps.order_by("order").first()
        client.post(reverse("continuity:activation-log", args=[activation.pk]), {"step": step.pk})
        assert activation.log_entries.filter(kind=LogEntryKind.STEP_REACHED, step=step).exists()
        response = client.post(reverse("workflow:transition", args=[
            "continuity", "planactivation", activation.pk,
        ]), {"target_status": "stood_down", "comment": "Water pumped out"})
        activation.refresh_from_db()
        assert activation.workflow_state == "stood_down", response.content[:500]
        assert activation.stood_down_by == user
        assert activation.achieved_recovery_minutes is not None

    def test_raise_finding(self):
        user = _user(*ALL)
        exercise = validated_exercise(outcome=ExerciseOutcome.FAIL)
        response = _client(user).post(reverse("continuity:exercise-raise-finding", args=[exercise.pk]), {
            "finding_type": "minor_nc",
        })
        finding = Finding.objects.get()
        assert response.status_code == 302
        assert finding.source == FindingSource.CONTINUITY_EXERCISE


class TestTenancy:
    def test_records_of_another_scope_answer_not_found(self):
        mine, other = ScopeFactory(), ScopeFactory()
        plan = ContinuityPlanFactory()
        plan.scopes.add(other)
        step = RecoveryStepFactory(plan=plan)
        analysis = BusinessImpactAnalysisFactory()
        analysis.scopes.add(other)
        entry = BiaEntryFactory(analysis=analysis)
        client = _client(_user(*ALL, scopes=[mine]))
        for url in (
            reverse("continuity:plan-detail", args=[plan.pk]),
            reverse("continuity:plan-update", args=[plan.pk]),
            reverse("continuity:step-create", args=[plan.pk]),
            reverse("continuity:step-update", args=[step.pk]),
            reverse("continuity:analysis-detail", args=[analysis.pk]),
            reverse("continuity:entry-create", args=[analysis.pk]),
            reverse("continuity:entry-update", args=[entry.pk]),
            reverse("continuity:entry-impacts", args=[entry.pk]),
        ):
            assert client.get(url).status_code == 404, url
        response = client.get(reverse("continuity:plan-list"))
        assert plan.name.encode() not in response.content

    def test_reader_cannot_act(self):
        plan = active_plan()
        client = _client(_user("continuity.plan.read", "continuity.activation.read"))
        assert client.get(reverse("continuity:plan-detail", args=[plan.pk])).status_code == 200
        response = client.post(reverse("continuity:activation-create"), {"plan": plan.pk, "reason": "x"})
        assert response.status_code == 302  # the house refusal : back to the dashboard, with a message
        assert response.url == "/"
        assert not PlanActivation.objects.exists()
        role = RoleFactory()
        assert role  # roles exist for the steps of the plan
