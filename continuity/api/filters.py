# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""FilterSets for module 10 (business continuity), README §5.

``status`` is the public alias of ``workflow_state``; related ids use the
``<relation>_id`` spelling. *Exercise overdue* and *RTO not met* are derived,
never a lifecycle step (RG-BCM-10, RG-BCM-13).
"""

import django_filters
from django.db.models import Q
from django.utils import timezone

from continuity.constants import ExerciseOutcome, ExerciseType, PlanType
from continuity.models import (
    BiaEntry,
    BusinessImpactAnalysis,
    ContinuityExercise,
    ContinuityPlan,
    PlanActivation,
    RecoveryStep,
)
from core.lifecycle import reportable_states


def exercise_overdue_q():
    """RG-BCM-13 : an active plan whose next exercise date has passed."""
    return Q(
        workflow_state__in=reportable_states(ContinuityPlan),
        next_exercise_due__isnull=False,
        next_exercise_due__lt=timezone.localdate(),
    )


class BusinessImpactAnalysisFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="workflow_state")
    scope_id = django_filters.UUIDFilter(field_name="scopes__id", distinct=True)
    owner_id = django_filters.UUIDFilter(field_name="owner_id")

    class Meta:
        model = BusinessImpactAnalysis
        fields = {"workflow_state": ["exact"]}


class BiaEntryFilter(django_filters.FilterSet):
    analysis_id = django_filters.UUIDFilter(field_name="analysis_id")
    activity_id = django_filters.UUIDFilter(field_name="activity_id")
    essential_asset_id = django_filters.UUIDFilter(field_name="essential_asset_id")

    class Meta:
        model = BiaEntry
        fields = []


class ContinuityPlanFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="workflow_state")
    plan_type = django_filters.ChoiceFilter(choices=PlanType.choices)
    scope_id = django_filters.UUIDFilter(field_name="scopes__id", distinct=True)
    owner_id = django_filters.UUIDFilter(field_name="owner_id")
    activity_id = django_filters.UUIDFilter(field_name="activities__id", distinct=True)
    essential_asset_id = django_filters.UUIDFilter(field_name="essential_assets__id", distinct=True)
    support_asset_id = django_filters.UUIDFilter(field_name="support_assets__id", distinct=True)
    site_id = django_filters.UUIDFilter(field_name="sites__id", distinct=True)
    exercise_overdue = django_filters.BooleanFilter(method="filter_exercise_overdue")
    rto_not_met = django_filters.BooleanFilter(method="filter_rto_not_met")

    class Meta:
        model = ContinuityPlan
        fields = {"workflow_state": ["exact"]}

    def filter_exercise_overdue(self, queryset, name, value):
        return queryset.filter(exercise_overdue_q()) if value else queryset.exclude(exercise_overdue_q())

    def filter_rto_not_met(self, queryset, name, value):
        # Derived from the steps and the latest validated analysis : read per plan.
        ids = [plan.pk for plan in queryset if plan.rto_not_met == value]
        return queryset.filter(pk__in=ids)


class RecoveryStepFilter(django_filters.FilterSet):
    plan_id = django_filters.UUIDFilter(field_name="plan_id")
    owner_role_id = django_filters.UUIDFilter(field_name="owner_role_id")

    class Meta:
        model = RecoveryStep
        fields = []


class ContinuityExerciseFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="workflow_state")
    plan_id = django_filters.UUIDFilter(field_name="plan_id")
    exercise_type = django_filters.ChoiceFilter(choices=ExerciseType.choices)
    outcome = django_filters.ChoiceFilter(choices=ExerciseOutcome.choices)
    scheduled_before = django_filters.DateFilter(field_name="scheduled_on", lookup_expr="lte")
    scheduled_after = django_filters.DateFilter(field_name="scheduled_on", lookup_expr="gte")

    class Meta:
        model = ContinuityExercise
        fields = {"workflow_state": ["exact"]}


class PlanActivationFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="workflow_state")
    plan_id = django_filters.UUIDFilter(field_name="plan_id")
    incident_id = django_filters.UUIDFilter(field_name="incident_id")

    class Meta:
        model = PlanActivation
        fields = {"workflow_state": ["exact"]}
