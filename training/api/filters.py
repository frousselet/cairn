# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""FilterSets for module 9 (training). ``status`` is the public alias of
``workflow_state``; related ids follow the ``<relation>_id`` spelling of the
spec (README §5)."""

import django_filters

from training.constants import EnrolmentStatus
from training.models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment


class TrainingCourseFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="workflow_state")
    course_type = django_filters.CharFilter(field_name="course_type")
    delivery = django_filters.CharFilter(field_name="delivery")
    owner_id = django_filters.UUIDFilter(field_name="owner_id")
    scope_id = django_filters.UUIDFilter(field_name="scopes__id")
    requirement_id = django_filters.UUIDFilter(field_name="requirements__id")

    class Meta:
        model = TrainingCourse
        fields = {"workflow_state": ["exact"]}


class CompetencyFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="workflow_state")
    role_id = django_filters.UUIDFilter(field_name="required_for_roles__id")
    group_id = django_filters.UUIDFilter(field_name="required_for_groups__id")
    course_id = django_filters.UUIDFilter(field_name="satisfied_by__id")
    scope_id = django_filters.UUIDFilter(field_name="scopes__id")

    class Meta:
        model = Competency
        fields = {"workflow_state": ["exact"]}


class TrainingCampaignFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="workflow_state")
    course_id = django_filters.UUIDFilter(field_name="course_id")
    scope_id = django_filters.UUIDFilter(field_name="scopes__id")
    due_before = django_filters.DateFilter(field_name="due_date", lookup_expr="lte")
    due_after = django_filters.DateFilter(field_name="due_date", lookup_expr="gte")

    class Meta:
        model = TrainingCampaign
        fields = {"workflow_state": ["exact"]}


class TrainingEnrolmentFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=EnrolmentStatus.choices)
    campaign_id = django_filters.UUIDFilter(field_name="campaign_id")
    course_id = django_filters.UUIDFilter(field_name="campaign__course_id")
    user_id = django_filters.UUIDFilter(field_name="user_id")
    channel = django_filters.CharFilter(field_name="channel")

    class Meta:
        model = TrainingEnrolment
        fields = []
