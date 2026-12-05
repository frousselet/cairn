# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The MCP surface of module 10 (README §6) : the same RG-BCM rules as the
web form and the REST API, the client acting as the authenticated user."""

import pytest
from django.utils import timezone

from assets.tests.factories import EssentialAssetFactory
from compliance.constants import FindingSource
from context.tests.factories import RoleFactory, ScopeFactory
from continuity.constants import ACTIVATION_STOOD_DOWN, BIA_IN_REVIEW, ExerciseOutcome, LogEntryKind
from continuity.models import PlanActivation
from continuity.tests.factories import (
    BiaEntryFactory,
    BusinessImpactAnalysisFactory,
    ContinuityPlanFactory,
    RecoveryStepFactory,
    active_plan,
    validated_exercise,
)
from continuity.tests.test_api import ALL, linkable, make_user
from incidents.tests.factories import IncidentFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(scope="module")
def server():
    from mcp.server import McpServer
    from mcp.tools import register_all_tools

    instance = McpServer()
    register_all_tools(instance)
    return instance


@pytest.fixture
def call(server):
    def _call(tool_name, user, /, **arguments):
        return server.get_tool(tool_name)["handler"](user, arguments)
    return _call


def is_error(result):
    return isinstance(result, dict) and result.get("isError") is True


class TestAnalysis:
    def test_create_add_entries_and_refuse_a_frozen_one(self, call):
        user = make_user(*ALL)
        analysis = call("create_business_impact_analysis", user, name="BIA 2026", owner_id=str(user.pk))
        assert not is_error(analysis), analysis
        asset = linkable(EssentialAssetFactory())
        refused = call("add_bia_entry", user, analysis_id=analysis["id"], essential_asset_id=str(asset.pk),
                       mtd_hours=24, rto_hours=48, rpo_hours=1)
        assert is_error(refused)  # RTO above MTD (RG-BCM-03)
        entry = call("add_bia_entry", user, analysis_id=analysis["id"], essential_asset_id=str(asset.pk),
                     mtd_hours=24, rto_hours=8, rpo_hours=1, impacts={"financial": [1, 2, 3, 4, 4]})
        assert not is_error(entry), entry
        listed = call("list_bia_entries", user, analysis_id=analysis["id"])
        assert [item["id"] for item in listed["items"]] == [entry["id"]]
        moved = call("transition_business_impact_analysis", user, id=analysis["id"], target_state=BIA_IN_REVIEW)
        assert moved["workflow_state"] == BIA_IN_REVIEW
        assert is_error(call("update_bia_entry", user, id=entry["id"], mtd_hours=1))
        assert is_error(call("update_business_impact_analysis", user, id=analysis["id"], name="Changed"))


class TestPlan:
    def test_steps_order_and_feasibility(self, call):
        user = make_user(*ALL)
        plan = ContinuityPlanFactory()
        role = RoleFactory()
        first = call("add_recovery_step", user, plan_id=str(plan.pk), title="Assess", owner_role_id=str(role.pk),
                     target_minutes=30)
        second = call("add_recovery_step", user, plan_id=str(plan.pk), title="Fail over",
                      owner_role_id=str(role.pk), target_minutes=120)
        assert not is_error(first) and not is_error(second), (first, second)
        ordered = call("reorder_recovery_steps", user, plan_id=str(plan.pk), step_ids=[second["id"], first["id"]])
        assert [step["id"] for step in ordered] == [second["id"], first["id"]]
        feasibility = call("get_plan_feasibility", user, plan_id=str(plan.pk))
        assert feasibility["recovery_minutes"] == 120

    def test_an_active_plan_is_revised_before_it_changes(self, call):
        user = make_user(*ALL)
        plan = active_plan()
        assert is_error(call("update_continuity_plan", user, id=str(plan.pk), strategy="Changed"))
        kept = call("update_continuity_plan", user, id=str(plan.pk), exercise_frequency_months=6)
        assert not is_error(kept), kept
        assert is_error(call("add_recovery_step", user, plan_id=str(plan.pk), title="Late",
                             owner_role_id=str(RoleFactory().pk), target_minutes=5))


class TestExercise:
    def test_plan_and_raise_a_finding(self, call):
        user = make_user(*ALL)
        draft = ContinuityPlanFactory()
        body = {"name": "Tabletop", "exercise_type": "tabletop", "scheduled_on": timezone.localdate().isoformat()}
        assert is_error(call("create_continuity_exercise", user, plan_id=str(draft.pk), **body))
        created = call("create_continuity_exercise", user, plan_id=str(active_plan().pk), **body)
        assert not is_error(created), created
        exercise = validated_exercise(outcome=ExerciseOutcome.PARTIAL)
        assert is_error(call("update_continuity_exercise", user, id=str(exercise.pk), outcome="success"))
        finding = call("raise_finding_from_exercise", user, exercise_id=str(exercise.pk), finding_type="observation")
        assert finding["source"] == FindingSource.CONTINUITY_EXERCISE


class TestActivation:
    def test_activate_log_and_stand_down(self, call):
        user = make_user(*ALL)
        plan = active_plan(steps=(30,))
        incident = IncidentFactory()
        activation = call("activate_continuity_plan", user, plan_id=str(plan.pk), reason="Flood",
                          incident_id=str(incident.pk))
        assert not is_error(activation), activation
        assert is_error(call("activate_continuity_plan", user, plan_id=str(plan.pk), reason="Again"))
        step = plan.steps.get()
        entry = call("add_activation_log_entry", user, activation_id=activation["id"], step_id=str(step.pk))
        assert entry["kind"] == LogEntryKind.STEP_REACHED
        ended = call("stand_down_activation", user, activation_id=activation["id"], comment="Restored")
        assert ended["status"] == ACTIVATION_STOOD_DOWN
        log = call("get_activation_log", user, activation_id=activation["id"])
        assert [row["kind"] for row in log["entries"]] == [
            LogEntryKind.ACTIVATED, LogEntryKind.STEP_REACHED, LogEntryKind.STOOD_DOWN,
        ]
        assert is_error(call("add_activation_log_entry", user, activation_id=activation["id"], text="Late"))

    def test_a_reader_cannot_activate(self, call):
        plan = active_plan()
        reader = make_user("continuity.plan.read", "continuity.activation.read")
        assert is_error(call("activate_continuity_plan", reader, plan_id=str(plan.pk), reason="x"))
        assert not PlanActivation.objects.exists()


class TestTenancy:
    def test_records_of_another_scope_are_not_found(self, call):
        mine, other = ScopeFactory(), ScopeFactory()
        plan = ContinuityPlanFactory()
        plan.scopes.add(other)
        step = RecoveryStepFactory(plan=plan)
        analysis = BusinessImpactAnalysisFactory()
        analysis.scopes.add(other)
        BiaEntryFactory(analysis=analysis)
        user = make_user(*ALL, scopes=[mine])
        assert call("list_continuity_plans", user)["items"] == []
        assert call("list_bia_entries", user)["items"] == []
        assert is_error(call("get_continuity_plan", user, id=str(plan.pk)))
        assert is_error(call("update_recovery_step", user, id=str(step.pk), title="Sneak"))
        assert is_error(call("add_recovery_step", user, plan_id=str(plan.pk), title="Sneak",
                             owner_role_id=str(RoleFactory().pk), target_minutes=5))
        assert is_error(call("create_continuity_plan", user, name="Nowhere", plan_type="crisis_management"))  # filed under one of my scopes
        filed = call("create_continuity_plan", user, name="Mine", plan_type="crisis_management",
                     scope_ids=[str(mine.pk)])
        assert not is_error(filed), filed
