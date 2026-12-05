# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""factory-boy factories for module 10 (business continuity).

Every factory produces a row in its lifecycle's draft step. Tests walk rows
forward with the helpers below, through the recorded transitions, never by
assigning ``workflow_state``.
"""

import factory
from django.utils import timezone

from accounts.tests.factories import UserFactory
from assets.tests.factories import EssentialAssetFactory
from context.tests.factories import RoleFactory
from continuity.constants import (
    BIA_IN_REVIEW,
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
    BiaEntry,
    BusinessImpactAnalysis,
    ContinuityExercise,
    ContinuityPlan,
    RecoveryStep,
)


class BusinessImpactAnalysisFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = BusinessImpactAnalysis
        skip_postgeneration_save = True

    name = factory.Sequence(lambda n: f"BIA {n}")
    owner = factory.SubFactory(UserFactory)
    created_by = factory.SelfAttribute("owner")


class BiaEntryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = BiaEntry

    analysis = factory.SubFactory(BusinessImpactAnalysisFactory)
    essential_asset = factory.SubFactory(EssentialAssetFactory)
    mtd_hours = 24
    rto_hours = 8
    rpo_hours = 4


class ContinuityPlanFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ContinuityPlan
        skip_postgeneration_save = True

    name = factory.Sequence(lambda n: f"Plan {n}")
    plan_type = PlanType.DISASTER_RECOVERY
    owner = factory.SubFactory(UserFactory)
    created_by = factory.SelfAttribute("owner")
    strategy = "Fail over to the secondary data centre."
    activation_criteria = "Primary data centre unavailable for more than one hour."


class RecoveryStepFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = RecoveryStep

    plan = factory.SubFactory(ContinuityPlanFactory)
    title = factory.Sequence(lambda n: f"Step {n}")
    owner_role = factory.SubFactory(RoleFactory)
    target_minutes = 60


class ContinuityExerciseFactory(factory.django.DjangoModelFactory):
    """Needs an active plan : build it with ``active_plan()``."""

    class Meta:
        model = ContinuityExercise

    plan = factory.LazyFunction(lambda: active_plan())
    name = factory.Sequence(lambda n: f"Exercise {n}")
    exercise_type = ExerciseType.TABLETOP
    scheduled_on = factory.LazyFunction(timezone.localdate)
    facilitator = factory.SubFactory(UserFactory)
    created_by = factory.SelfAttribute("facilitator")


def validated_analysis(user=None, entries=None, **kwargs):
    """An analysis walked to validated, with one complete entry by default."""
    analysis = BusinessImpactAnalysisFactory(**kwargs)
    for entry in entries if entries is not None else [{}]:
        BiaEntryFactory(analysis=analysis, **entry)
    analysis.transition_to(BIA_IN_REVIEW, user)
    analysis.transition_to(BIA_VALIDATED, user)
    analysis.refresh_from_db()
    return analysis


def active_plan(user=None, steps=(60,), **kwargs):
    """A plan walked to active, covering one essential asset, with one step
    per target time given."""
    plan = ContinuityPlanFactory(**kwargs)
    plan.essential_assets.add(EssentialAssetFactory())
    for minutes in steps:
        RecoveryStepFactory(plan=plan, target_minutes=minutes)
    plan.transition_to(PLAN_IN_REVIEW, user)
    plan.transition_to(PLAN_ACTIVE, user)
    plan.refresh_from_db()
    return plan


def validated_exercise(user=None, outcome=ExerciseOutcome.SUCCESS, **kwargs):
    exercise = ContinuityExerciseFactory(**kwargs)
    exercise.conducted_on = timezone.localdate()
    exercise.outcome = outcome
    exercise.achieved_recovery_minutes = 90
    if outcome != ExerciseOutcome.SUCCESS:
        exercise.lessons_learned = "The failover runbook was out of date."
    exercise.save()
    exercise.transition_to(EXERCISE_CONDUCTED, user)
    exercise.transition_to(EXERCISE_VALIDATED, user)
    exercise.refresh_from_db()
    return exercise
