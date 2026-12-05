# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The platform surfaces of module 10 (README §8) : calendar, dashboard
widget, kanban, search, indicators and the daily sweep."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from accounts.models import Notification
from accounts.tests.factories import UserFactory
from context.constants import PredefinedIndicatorSource
from context.models import Indicator
from context.tests.factories import ScopeFactory
from continuity.constants import ExerciseType
from continuity.integrations import continuity_dashboard_context
from continuity.models import ContinuityPlan
from continuity.services import activate_plan
from continuity.tests.factories import (
    ContinuityExerciseFactory,
    active_plan,
    validated_analysis,
)
from continuity.tests.test_api import ALL, make_user
from core.kanban import build_kanban_cards
from core.views import ALL_CATEGORIES, CATEGORY_LABELS, get_calendar_events

pytestmark = pytest.mark.django_db


def _overdue(plan, days=3):
    ContinuityPlan.objects.filter(pk=plan.pk).update(next_exercise_due=timezone.localdate() - timedelta(days=days))
    plan.refresh_from_db()
    return plan


class TestCalendar:
    def test_exercises_and_reviews_are_dated(self):
        assert "continuity" in ALL_CATEGORIES and "continuity" in CATEGORY_LABELS
        superuser = UserFactory(is_superuser=True)
        plan = active_plan()
        exercise = ContinuityExerciseFactory(plan=plan, scheduled_on=timezone.localdate() + timedelta(days=5))
        events = get_calendar_events(superuser, categories=["continuity"])
        urls = {event["url"] for event in events}
        assert reverse("continuity:plan-detail", args=[plan.pk]) in urls
        assert reverse("continuity:exercise-detail", args=[exercise.pk]) in urls

    def test_a_reader_of_another_scope_sees_nothing(self):
        plan = active_plan()
        plan.scopes.add(ScopeFactory())
        user = make_user(*ALL, scopes=[ScopeFactory()])
        assert get_calendar_events(user, categories=["continuity"]) == []


class TestDashboard:
    def test_activations_first_then_gaps(self):
        superuser = UserFactory(is_superuser=True)
        plan = _overdue(active_plan(steps=(600,)))
        validated_analysis(entries=[{
            "essential_asset": plan.essential_assets.get(), "mtd_hours": 24, "rto_hours": 4, "rpo_hours": 1,
        }])
        activate_plan(plan, superuser, "Flood")
        ctx = continuity_dashboard_context(superuser, timezone.localdate())
        assert [a.plan for a in ctx["continuity_active_activations"]] == [plan]
        assert ctx["continuity_rto_not_met"] == [plan]
        assert ctx["continuity_exercise_overdue"][0]["days_late"] == 3
        response = self._client(superuser).get(reverse("home"))
        assert response.status_code == 200

    def test_without_permission_the_widget_is_empty(self):
        active_plan()
        ctx = continuity_dashboard_context(make_user("context.scope.read"), timezone.localdate())
        assert ctx["continuity_active_plan_count"] == 0

    @staticmethod
    def _client(user):
        from django.test import Client

        client = Client()
        client.force_login(user)
        return client


class TestKanban:
    def test_my_planned_exercises_and_my_steps(self):
        user = make_user(*ALL)
        plan = active_plan()
        step = plan.steps.get()
        step.owner_role.assigned_users.add(user)
        ContinuityExerciseFactory(plan=plan, facilitator=user, exercise_type=ExerciseType.SIMULATION)
        activate_plan(plan, user, "Flood")
        types = {card["type_key"] for card in build_kanban_cards(user)}
        assert {"continuity_exercise", "recovery_step"} <= types


class TestSearch:
    def test_a_plan_is_found_by_its_name(self):
        superuser = UserFactory(is_superuser=True)
        active_plan(name="Data centre recovery")
        from django.test import Client

        client = Client()
        client.force_login(superuser)
        response = client.get(reverse("global-search"), {"q": "Data centre"})
        labels = [group["label"] for group in response.json()["results"]]
        assert "Continuity plans" in labels


class TestIndicators:
    def _value(self, source):
        indicator = Indicator(is_internal=True, internal_source=source)
        return indicator.compute_internal_value()

    def test_plans_exercised_on_time(self):
        active_plan()
        _overdue(active_plan())
        assert self._value(PredefinedIndicatorSource.PLANS_EXERCISED_ON_TIME) == "50.0"

    def test_critical_activities_covered(self):
        plan = active_plan()
        validated_analysis(entries=[
            {"essential_asset": plan.essential_assets.get(), "mtd_hours": 8, "rto_hours": 4, "rpo_hours": 1},
            {"mtd_hours": 12, "rto_hours": 4, "rpo_hours": 1},
        ])
        assert self._value(PredefinedIndicatorSource.CRITICAL_ACTIVITIES_COVERED) == "50.0"


class TestSweep:
    def test_reminders_are_sent_once(self):
        plan = _overdue(active_plan())
        due_soon = active_plan()
        ContinuityPlan.objects.filter(pk=due_soon.pk).update(next_exercise_due=timezone.localdate() + timedelta(days=10))
        analysis = validated_analysis()
        type(analysis).objects.filter(pk=analysis.pk).update(validated_at=timezone.now() - timedelta(days=400))
        out = StringIO()
        call_command("continuity_sweep", stdout=out)
        assert "Sent 1 exercise-due, 1 exercise-overdue and 1 review-due reminder(s)." in out.getvalue()
        assert Notification.objects.filter(recipient=plan.owner).exists()
        out = StringIO()
        call_command("continuity_sweep", stdout=out)
        assert "Sent 0 exercise-due, 0 exercise-overdue and 0 review-due reminder(s)." in out.getvalue()
