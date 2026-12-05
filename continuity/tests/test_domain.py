# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The rules of module 10 (business continuity), RG-BCM-01 to RG-BCM-19."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.constants import NotificationType
from accounts.models import Notification
from accounts.tests.factories import UserFactory
from assets.tests.factories import EssentialAssetFactory
from compliance.constants import FindingSource, FindingType
from context.tests.factories import ActivityFactory, RoleFactory, ScopeFactory
from continuity.constants import (
    ACTIVATION_ACTIVE,
    ACTIVATION_STOOD_DOWN,
    BIA_IN_REVIEW,
    BIA_SUPERSEDED,
    BIA_VALIDATED,
    EXERCISE_CONDUCTED,
    PLAN_ACTIVE,
    PLAN_DRAFT,
    PLAN_IN_REVIEW,
    PLAN_RETIRED,
    ExerciseOutcome,
    LogEntryKind,
)
from continuity.models import ActivationLogEntry, BiaEntry, ContinuityExercise, PlanActivation
from continuity.models.bia import format_hours, time_window_errors
from continuity.models.plan import move_step
from continuity.services import activate_plan, add_log_entry, stand_down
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
from core.lifecycle import DomainRefusalError, LifecycleProtectedError, resolve_lifecycle

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("model, name", [
    ("BusinessImpactAnalysis", "business_impact_analysis"),
    ("ContinuityPlan", "continuity_plan"),
    ("ContinuityExercise", "continuity_exercise"),
    ("PlanActivation", "plan_activation"),
])
def test_each_model_runs_its_lifecycle(model, name):
    from continuity import models

    assert resolve_lifecycle(getattr(models, model)).name == name


# ── Business impact analysis ────────────────────────────────


class TestBiaEntry:
    def test_targets_exactly_one(self):
        analysis = BusinessImpactAnalysisFactory()
        entry = BiaEntry(analysis=analysis, activity=ActivityFactory(), essential_asset=EssentialAssetFactory())
        with pytest.raises(ValidationError):
            entry.full_clean()
        with pytest.raises(ValidationError):
            BiaEntry(analysis=analysis).full_clean()

    def test_same_target_once_per_analysis(self):
        entry = BiaEntryFactory()
        duplicate = BiaEntry(analysis=entry.analysis, essential_asset=entry.essential_asset)
        with pytest.raises(ValidationError, match="already assessed"):
            duplicate.full_clean()

    def test_rto_cannot_exceed_mtd(self):
        entry = BiaEntryFactory.build(analysis=BusinessImpactAnalysisFactory(), mtd_hours=4, rto_hours=8)
        entry.essential_asset = EssentialAssetFactory()
        with pytest.raises(ValidationError) as exc:
            entry.full_clean()
        assert "rto_hours" in exc.value.message_dict

    def test_decreasing_impact_refused(self):
        entry = BiaEntryFactory()
        entry.impacts = {"financial": [1, 3, 2]}
        with pytest.raises(ValidationError) as exc:
            entry.full_clean()
        assert "impacts" in exc.value.message_dict

    def test_scores_out_of_range_refused(self):
        entry = BiaEntryFactory()
        entry.impacts = {"financial": [5]}
        with pytest.raises(ValidationError):
            entry.full_clean()

    def test_suggested_mtd_is_start_of_first_unacceptable_window(self):
        entry = BiaEntryFactory()
        entry.impacts = {"operational": [1, 2, 3, 4, 4], "financial": [1, 1, 2, 3, 4]}
        entry.full_clean()
        # 3 is reached in the 72h window, which starts at 24 hours.
        assert entry.suggested_mtd_hours == Decimal(24)
        assert entry.worst_impact == 4

    def test_entries_frozen_outside_draft(self):
        entry = BiaEntryFactory()
        entry.analysis.transition_to(BIA_IN_REVIEW, None)
        entry.notes = "changed"
        with pytest.raises(LifecycleProtectedError):
            entry.save()
        with pytest.raises(LifecycleProtectedError):
            entry.delete()
        with pytest.raises(LifecycleProtectedError), transaction.atomic():
            entry.support_assets.clear()


class TestBiaLifecycle:
    def test_submit_needs_complete_entries(self):
        analysis = BusinessImpactAnalysisFactory()
        with pytest.raises(DomainRefusalError):
            analysis.transition_to(BIA_IN_REVIEW, None)
        BiaEntryFactory(analysis=analysis, rpo_hours=None)
        with pytest.raises(DomainRefusalError):
            analysis.transition_to(BIA_IN_REVIEW, None)

    def test_validation_writes_asset_figures_with_a_reason(self):
        asset = EssentialAssetFactory()
        user = UserFactory()
        analysis = validated_analysis(
            user, entries=[{"essential_asset": asset, "mtd_hours": 72, "rto_hours": 24, "rpo_hours": Decimal("0.5")}],
        )
        asset.refresh_from_db()
        assert asset.max_tolerable_downtime == "3 days"
        assert asset.recovery_time_objective == "24 h"
        assert asset.recovery_point_objective == "0.5 h"
        latest = asset.history.first()
        assert latest.history_change_reason == f"From {analysis.reference}"
        assert analysis.validated_by == user and analysis.validated_at is not None

    def test_validation_supersedes_the_previous_of_the_same_scopes(self):
        scope, other = ScopeFactory(), ScopeFactory()
        first = BusinessImpactAnalysisFactory()
        first.scopes.add(scope)
        BiaEntryFactory(analysis=first)
        first.transition_to(BIA_IN_REVIEW, None)
        first.transition_to(BIA_VALIDATED, None)
        elsewhere = BusinessImpactAnalysisFactory()
        elsewhere.scopes.add(other)
        BiaEntryFactory(analysis=elsewhere)
        elsewhere.transition_to(BIA_IN_REVIEW, None)
        elsewhere.transition_to(BIA_VALIDATED, None)

        second = BusinessImpactAnalysisFactory()
        second.scopes.add(scope)
        BiaEntryFactory(analysis=second)
        second.transition_to(BIA_IN_REVIEW, None)
        second.transition_to(BIA_VALIDATED, None)

        first.refresh_from_db()
        elsewhere.refresh_from_db()
        assert first.workflow_state == BIA_SUPERSEDED
        assert first.superseded_by == second
        assert elsewhere.workflow_state == BIA_VALIDATED

    def test_time_windows(self):
        assert time_window_errors(["4h", "24h", "1w"]) is None
        assert time_window_errors(["24h", "4h"])
        assert time_window_errors(["4x"])
        assert time_window_errors([])

    def test_format_hours(self):
        assert format_hours(Decimal(4)) == "4 h"
        assert format_hours(Decimal(24)) == "24 h"
        assert format_hours(Decimal(168)) == "7 days"


# ── Continuity plans ────────────────────────────────────────


class TestPlan:
    def test_approval_needs_steps_and_coverage(self):
        plan = ContinuityPlanFactory()
        with pytest.raises(DomainRefusalError):
            plan.transition_to(PLAN_IN_REVIEW, None)
        plan.activities.add(ActivityFactory())
        with pytest.raises(DomainRefusalError):
            plan.transition_to(PLAN_IN_REVIEW, None)
        RecoveryStepFactory(plan=plan)
        plan.transition_to(PLAN_IN_REVIEW, None)

    def test_steps_in_order_of_their_target(self):
        plan = ContinuityPlanFactory()
        plan.activities.add(ActivityFactory())
        RecoveryStepFactory(plan=plan, target_minutes=120)
        RecoveryStepFactory(plan=plan, target_minutes=30)
        with pytest.raises(DomainRefusalError):
            plan.transition_to(PLAN_IN_REVIEW, None)
        move_step(plan.steps.get(target_minutes=30), -1)
        plan.transition_to(PLAN_IN_REVIEW, None)

    def test_approval_stamps_and_schedules_the_first_exercise(self):
        user = UserFactory()
        plan = active_plan(user, exercise_frequency_months=6)
        assert plan.approved_by == user and plan.approved_at is not None
        assert plan.next_exercise_due is not None
        assert plan.next_exercise_due > timezone.localdate()

    def test_steps_and_coverage_frozen_while_active(self):
        plan = active_plan()
        with pytest.raises(LifecycleProtectedError):
            RecoveryStepFactory(plan=plan)
        with pytest.raises(LifecycleProtectedError):
            plan.steps.first().delete()
        activity = ActivityFactory()
        with pytest.raises(LifecycleProtectedError), transaction.atomic():
            plan.activities.add(activity)
        plan.transition_to(PLAN_DRAFT, None, comment="New site")
        plan.activities.add(ActivityFactory())
        RecoveryStepFactory(plan=plan, target_minutes=90)

    def test_feasibility_follows_the_covered_rto(self):
        asset = EssentialAssetFactory()
        validated_analysis(entries=[{"essential_asset": asset, "mtd_hours": 8, "rto_hours": 2, "rpo_hours": 1}])
        plan = ContinuityPlanFactory()
        plan.essential_assets.add(asset)
        RecoveryStepFactory(plan=plan, target_minutes=60)
        assert plan.smallest_covered_rto_hours == Decimal(2)
        assert not plan.rto_not_met
        RecoveryStepFactory(plan=plan, target_minutes=180)
        assert plan.recovery_minutes == 180
        assert plan.rto_not_met
        assert plan.feasibility()["rto_not_met"] is True

    def test_retire_refused_while_activated(self):
        plan = active_plan()
        activation = activate_plan(plan, UserFactory(), "Fire in the data centre")
        with pytest.raises(DomainRefusalError):
            plan.transition_to(PLAN_RETIRED, None, comment="Obsolete")
        stand_down(activation, UserFactory(), "Back to normal")
        plan.transition_to(PLAN_RETIRED, None, comment="Obsolete")


# ── Exercises ───────────────────────────────────────────────


class TestExercise:
    def test_tests_an_active_plan(self):
        with pytest.raises(ValidationError):
            ContinuityExerciseFactory(plan=ContinuityPlanFactory())

    def test_record_results_needs_date_and_outcome(self):
        exercise = ContinuityExerciseFactory()
        with pytest.raises(DomainRefusalError):
            exercise.transition_to(EXERCISE_CONDUCTED, None)
        exercise.conducted_on = timezone.localdate()
        exercise.outcome = ExerciseOutcome.FAIL
        exercise.save()
        with pytest.raises(DomainRefusalError):
            exercise.transition_to(EXERCISE_CONDUCTED, None)
        exercise.lessons_learned = "Backups were not restorable."
        exercise.save()
        exercise.transition_to(EXERCISE_CONDUCTED, None)

    def test_results_frozen_once_conducted(self):
        exercise = ContinuityExerciseFactory(conducted_on=timezone.localdate(), outcome=ExerciseOutcome.SUCCESS)
        exercise.transition_to(EXERCISE_CONDUCTED, None)
        exercise.outcome = ExerciseOutcome.FAIL
        with pytest.raises(ValidationError):
            exercise.save()

    def test_validation_moves_the_next_exercise_date(self):
        plan = active_plan(exercise_frequency_months=12)
        exercise = validated_exercise(plan=plan)
        plan.refresh_from_db()
        assert plan.last_exercised_on == exercise.conducted_on
        assert plan.next_exercise_due.year == exercise.conducted_on.year + 1
        assert not plan.is_exercise_overdue

    def test_objective_met(self):
        asset = EssentialAssetFactory()
        validated_analysis(entries=[{"essential_asset": asset, "mtd_hours": 4, "rto_hours": 1, "rpo_hours": 1}])
        plan = ContinuityPlanFactory()
        plan.essential_assets.add(asset)
        RecoveryStepFactory(plan=plan, target_minutes=30)
        plan.transition_to(PLAN_IN_REVIEW, None)
        plan.transition_to(PLAN_ACTIVE, None)
        exercise = validated_exercise(plan=plan)
        assert exercise.objective_met is False  # 90 minutes achieved, 60 allowed
        exercise.achieved_recovery_minutes = 45
        assert exercise.objective_met is True

    def test_failed_exercise_raises_one_finding(self):
        plan = active_plan()
        user = UserFactory()
        exercise = validated_exercise(plan=plan, outcome=ExerciseOutcome.PARTIAL)
        assert exercise.needs_finding
        finding = exercise.raise_finding(user, FindingType.MINOR_NON_CONFORMITY)
        assert finding.source == FindingSource.CONTINUITY_EXERCISE
        assert finding.continuity_exercise == exercise
        assert finding.description == exercise.lessons_learned
        with pytest.raises(DomainRefusalError):
            exercise.raise_finding(user, FindingType.MINOR_NON_CONFORMITY)

    def test_successful_exercise_raises_none(self):
        exercise = validated_exercise()
        with pytest.raises(DomainRefusalError):
            exercise.raise_finding(UserFactory(), FindingType.MINOR_NON_CONFORMITY)


# ── Activations ─────────────────────────────────────────────


class TestActivation:
    def test_activation_runs_the_recorded_transition_and_notifies(self):
        owner, responder = UserFactory(), UserFactory()
        role = RoleFactory()
        role.assigned_users.add(responder)
        plan = ContinuityPlanFactory(owner=owner)
        plan.activities.add(ActivityFactory())
        RecoveryStepFactory(plan=plan, owner_role=role)
        plan.transition_to(PLAN_IN_REVIEW, None)
        plan.transition_to(PLAN_ACTIVE, None)
        actor = UserFactory()
        activation = activate_plan(plan, actor, "Ransomware on the file servers")
        assert activation.workflow_state == ACTIVATION_ACTIVE
        assert activation.history.filter(workflow_state=ACTIVATION_ACTIVE).exists()
        assert activation.log_entries.get().kind == LogEntryKind.ACTIVATED
        notified = set(
            Notification.objects.filter(notification_type=NotificationType.PLAN_ACTIVATED)
            .values_list("recipient_id", flat=True)
        )
        assert notified == {owner.pk, responder.pk}

    def test_only_an_active_plan_and_once(self):
        with pytest.raises(DomainRefusalError):
            activate_plan(ContinuityPlanFactory(), UserFactory(), "Flood")
        plan = active_plan()
        activate_plan(plan, UserFactory(), "Flood")
        with pytest.raises(DomainRefusalError):
            activate_plan(plan, UserFactory(), "Flood again")
        assert PlanActivation.objects.filter(plan=plan).count() == 1

    def test_log_is_write_once(self):
        activation = activate_plan(active_plan(), UserFactory(), "Power cut")
        entry = add_log_entry(activation, UserFactory(), "Generators started")
        entry.text = "rewritten"
        with pytest.raises(LifecycleProtectedError):
            entry.save()
        with pytest.raises(LifecycleProtectedError):
            entry.delete()

    def test_step_reached_once_and_stand_down_records_the_time(self):
        plan = active_plan(steps=(30, 60))
        user = UserFactory()
        activation = activate_plan(plan, user, "Power cut")
        first, second = plan.steps.order_by("order")
        add_log_entry(activation, user, "", step=first)
        with pytest.raises(DomainRefusalError):
            add_log_entry(activation, user, "", step=first)
        last = add_log_entry(activation, user, "", step=second)
        PlanActivation.objects.filter(pk=activation.pk).update(
            activated_at=last.logged_at - timedelta(minutes=75),
        )
        activation.refresh_from_db()
        stand_down(activation, user, "Service restored")
        activation.refresh_from_db()
        assert activation.workflow_state == ACTIVATION_STOOD_DOWN
        assert activation.stood_down_by == user
        assert activation.achieved_recovery_minutes == 75
        assert activation.log_entries.last().kind == LogEntryKind.STOOD_DOWN
        with pytest.raises(DomainRefusalError):
            add_log_entry(activation, user, "Too late")

    def test_activation_does_not_reset_the_exercise_date(self):
        plan = active_plan()
        due = plan.next_exercise_due
        activation = activate_plan(plan, UserFactory(), "Flood")
        stand_down(activation, UserFactory(), "Done")
        plan.refresh_from_db()
        assert plan.next_exercise_due == due

    def test_log_entry_count(self):
        activation = activate_plan(active_plan(), UserFactory(), "Flood")
        stand_down(activation, UserFactory(), "Done")
        assert ActivationLogEntry.objects.filter(activation=activation).count() == 2
        assert ContinuityExercise.objects.count() == 0
