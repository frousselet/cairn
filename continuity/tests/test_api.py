# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The REST surface of module 10 (README §5) : permissions, tenancy and the
RG-BCM rules as a client meets them."""

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Group, Permission
from accounts.tests.factories import UserFactory
from assets.tests.factories import EssentialAssetFactory
from compliance.constants import FindingSource
from compliance.models import Finding
from context.tests.factories import RoleFactory, ScopeFactory
from continuity.constants import (
    ACTIVATION_ACTIVE,
    BIA_IN_REVIEW,
    BIA_VALIDATED,
    EXERCISE_PLANNED,
    ExerciseOutcome,
    LogEntryKind,
)
from continuity.models import BiaEntry, ContinuityExercise, PlanActivation
from continuity.tests.factories import (
    BiaEntryFactory,
    BusinessImpactAnalysisFactory,
    ContinuityPlanFactory,
    RecoveryStepFactory,
    active_plan,
    validated_exercise,
)
from core.lifecycle import linkable_states
from incidents.tests.factories import IncidentFactory

pytestmark = pytest.mark.django_db

BASE = "/api/v1/continuity"
FEATURES = ("bia", "plan", "exercise", "activation")
ALL = tuple(f"continuity.{f}.{a}" for f in FEATURES for a in ("create", "read", "update", "delete", "approve"))


def make_user(*codenames, scopes=()):
    user = UserFactory()
    group = Group.objects.create(name=f"g-{user.pk}")
    group.permissions.set(Permission.objects.filter(codename__in=codenames))
    if scopes:
        group.allowed_scopes.set(scopes)
    group.users.add(user)
    return user


def api(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def data(response):
    body = response.json()
    if isinstance(body, dict) and "data" in body and set(body) <= {"status", "data", "meta"}:
        return body["data"]
    return body


def rows(response):
    body = data(response)
    return body["results"] if isinstance(body, dict) and "results" in body else body


def linkable(record):
    type(record).objects.filter(pk=record.pk).update(workflow_state=sorted(linkable_states(type(record)))[0])
    return record


class TestAnalyses:
    def test_create_entries_and_validate(self):
        user = make_user(*ALL)
        client = api(user)
        response = client.post(f"{BASE}/analyses/", {"name": "BIA 2026", "owner": str(user.pk)}, format="json")
        assert response.status_code == 201, response.content
        analysis_id = data(response)["id"]
        asset = linkable(EssentialAssetFactory())
        response = client.post(f"{BASE}/bia-entries/", {
            "analysis": analysis_id, "essential_asset": str(asset.pk),
            "mtd_hours": "24", "rto_hours": "48", "rpo_hours": "1",
        }, format="json")
        assert response.status_code == 400  # RTO above MTD (RG-BCM-03)
        response = client.post(f"{BASE}/bia-entries/", {
            "analysis": analysis_id, "essential_asset": str(asset.pk),
            "mtd_hours": "24", "rto_hours": "8", "rpo_hours": "1",
            "impacts": {"financial": [1, 3, 2, 4, 4]},
        }, format="json")
        assert response.status_code == 400  # a decreasing series (RG-BCM-02)
        response = client.post(f"{BASE}/bia-entries/", {
            "analysis": analysis_id, "essential_asset": str(asset.pk),
            "mtd_hours": "24", "rto_hours": "8", "rpo_hours": "1",
            "impacts": {"financial": [1, 2, 3, 4, 4]},
        }, format="json")
        assert response.status_code == 201, response.content
        assert data(response)["suggested_mtd_hours"] == 24.0  # the start of the window where it reaches 3
        for target in (BIA_IN_REVIEW, BIA_VALIDATED):
            response = client.post(f"{BASE}/analyses/{analysis_id}/transition/", {"target_state": target}, format="json")
            assert response.status_code == 200, response.content
        asset.refresh_from_db()
        assert asset.recovery_time_objective == "8 h"  # RG-BCM-05

    def test_a_frozen_analysis_refuses_edits(self):
        analysis = BusinessImpactAnalysisFactory()
        entry = BiaEntryFactory(analysis=analysis)
        analysis.transition_to(BIA_IN_REVIEW, None)
        client = api(make_user(*ALL))
        response = client.patch(f"{BASE}/analyses/{analysis.pk}/", {"name": "Changed"}, format="json")
        assert response.status_code == 400
        response = client.patch(f"{BASE}/bia-entries/{entry.pk}/", {"mtd_hours": "1"}, format="json")
        assert response.status_code == 400
        response = client.delete(f"{BASE}/bia-entries/{entry.pk}/")
        assert response.status_code == 409
        assert BiaEntry.objects.filter(pk=entry.pk).exists()


class TestPlans:
    def test_steps_feasibility_and_revision(self):
        plan = active_plan(steps=(30, 600))
        asset = plan.essential_assets.get()
        from continuity.tests.factories import validated_analysis

        validated_analysis(entries=[{"essential_asset": asset, "mtd_hours": 24, "rto_hours": 4, "rpo_hours": 1}])
        client = api(make_user(*ALL))
        body = data(client.get(f"{BASE}/plans/{plan.pk}/"))
        assert body["recovery_minutes"] == 600
        assert body["rto_not_met"] is True
        assert [row["id"] for row in rows(client.get(f"{BASE}/plans/?rto_not_met=true"))] == [str(plan.pk)]
        response = client.patch(f"{BASE}/plans/{plan.pk}/", {"strategy": "Changed"}, format="json")
        assert response.status_code == 400  # RG-BCM-08
        response = client.post(f"{BASE}/recovery-steps/", {
            "plan": str(plan.pk), "title": "Late", "owner_role": str(RoleFactory().pk), "target_minutes": 5,
        }, format="json")
        assert response.status_code == 400
        response = client.post(f"{BASE}/plans/{plan.pk}/transition/", {"target_state": "draft"}, format="json")
        assert response.status_code == 400  # Revise asks for a comment
        response = client.post(f"{BASE}/plans/{plan.pk}/transition/", {
            "target_state": "draft", "comment": "New site",
        }, format="json")
        assert response.status_code == 200, response.content
        response = client.patch(f"{BASE}/plans/{plan.pk}/", {"strategy": "Changed"}, format="json")
        assert response.status_code == 200


class TestExercises:
    def test_an_exercise_tests_an_active_plan_and_raises_a_finding(self):
        user = make_user(*ALL)
        client = api(user)
        draft = ContinuityPlanFactory()
        payload = {"name": "Tabletop", "exercise_type": "tabletop", "scheduled_on": timezone.localdate().isoformat()}
        response = client.post(f"{BASE}/exercises/", {**payload, "plan": str(draft.pk)}, format="json")
        assert response.status_code == 400
        plan = active_plan()
        response = client.post(f"{BASE}/exercises/", {**payload, "plan": str(plan.pk)}, format="json")
        assert response.status_code == 201, response.content
        assert ContinuityExercise.objects.get().workflow_state == EXERCISE_PLANNED
        exercise = validated_exercise(outcome=ExerciseOutcome.FAIL)
        response = client.patch(f"{BASE}/exercises/{exercise.pk}/", {"outcome": "success"}, format="json")
        assert response.status_code == 400  # frozen results (RG-BCM-12)
        response = client.post(f"{BASE}/exercises/{exercise.pk}/raise-finding/", {"finding_type": "minor_nc"},
                               format="json")
        assert response.status_code == 201, response.content
        assert Finding.objects.get().source == FindingSource.CONTINUITY_EXERCISE
        response = client.post(f"{BASE}/exercises/{exercise.pk}/raise-finding/", {"finding_type": "minor_nc"},
                               format="json")
        assert response.status_code == 400


class TestActivations:
    def test_declare_log_and_stand_down(self):
        user = make_user(*ALL)
        client = api(user)
        plan = active_plan(steps=(30, 60))
        incident = IncidentFactory()
        response = client.post(f"{BASE}/activations/", {
            "plan": str(plan.pk), "reason": "Flood", "incident": str(incident.pk),
        }, format="json")
        assert response.status_code == 201, response.content
        activation_id = data(response)["id"]
        assert data(response)["status"] == ACTIVATION_ACTIVE
        response = client.post(f"{BASE}/activations/", {"plan": str(plan.pk), "reason": "Again"}, format="json")
        assert response.status_code == 400  # one active activation per plan (RG-BCM-16)
        step = plan.steps.order_by("order").first()
        response = client.post(f"{BASE}/activations/{activation_id}/log/", {"step_id": str(step.pk)}, format="json")
        assert response.status_code == 201, response.content
        assert data(response)["kind"] == LogEntryKind.STEP_REACHED
        log = data(client.get(f"{BASE}/activations/{activation_id}/log/"))
        assert [row["kind"] for row in log] == [LogEntryKind.ACTIVATED, LogEntryKind.STEP_REACHED]
        assert client.patch(f"{BASE}/activations/{activation_id}/", {"reason": "x"}, format="json").status_code == 405
        assert client.delete(f"{BASE}/activations/{activation_id}/").status_code == 405
        response = client.post(f"{BASE}/activations/{activation_id}/transition/", {
            "target_state": "stood_down", "comment": "Water pumped out",
        }, format="json")
        assert response.status_code == 200, response.content
        assert data(response)["stood_down_by"] == str(user.pk)

    def test_a_reader_cannot_declare(self):
        plan = active_plan()
        client = api(make_user("continuity.plan.read", "continuity.activation.read"))
        response = client.post(f"{BASE}/activations/", {"plan": str(plan.pk), "reason": "x"}, format="json")
        assert response.status_code == 403
        assert not PlanActivation.objects.exists()


class TestTenancy:
    def test_records_of_another_scope_are_not_found(self):
        mine, other = ScopeFactory(), ScopeFactory()
        plan = ContinuityPlanFactory()
        plan.scopes.add(other)
        step = RecoveryStepFactory(plan=plan)
        analysis = BusinessImpactAnalysisFactory()
        analysis.scopes.add(other)
        entry = BiaEntryFactory(analysis=analysis)
        client = api(make_user(*ALL, scopes=[mine]))
        for url in (
            f"{BASE}/plans/{plan.pk}/", f"{BASE}/recovery-steps/{step.pk}/",
            f"{BASE}/analyses/{analysis.pk}/", f"{BASE}/bia-entries/{entry.pk}/",
        ):
            assert client.get(url).status_code == 404, url
        assert rows(client.get(f"{BASE}/plans/")) == []
        response = client.post(f"{BASE}/recovery-steps/", {
            "plan": str(plan.pk), "title": "Sneak", "owner_role": str(RoleFactory().pk), "target_minutes": 5,
        }, format="json")
        assert response.status_code == 400
