# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import django_filters

from compliance.constants import FindingSource, FindingType
from compliance.models import (
    ComplianceActionPlan,
    ComplianceAssessment,
    Finding,
    Framework,
    Requirement,
    RequirementMapping,
    Section,
)


class FrameworkFilter(django_filters.FilterSet):
    scope = django_filters.UUIDFilter(field_name="scopes", lookup_expr="exact")
    compliance_level_min = django_filters.NumberFilter(
        field_name="compliance_level", lookup_expr="gte"
    )
    compliance_level_max = django_filters.NumberFilter(
        field_name="compliance_level", lookup_expr="lte"
    )

    class Meta:
        model = Framework
        fields = {
            "type": ["exact"],
            "category": ["exact"],
            "is_mandatory": ["exact"],
            "is_applicable": ["exact"],
            "applicability_managed_by_risks": ["exact"],
            "status": ["exact"],
            "owner": ["exact"],
        }


class SectionFilter(django_filters.FilterSet):
    framework = django_filters.UUIDFilter(field_name="framework_id")

    class Meta:
        model = Section
        fields = {
            "framework": ["exact"],
        }


class RequirementFilter(django_filters.FilterSet):
    framework = django_filters.UUIDFilter(field_name="framework_id")
    section = django_filters.UUIDFilter(field_name="section_id")
    compliance_level_min = django_filters.NumberFilter(
        field_name="compliance_level", lookup_expr="gte"
    )
    compliance_level_max = django_filters.NumberFilter(
        field_name="compliance_level", lookup_expr="lte"
    )

    class Meta:
        model = Requirement
        fields = {
            "type": ["exact"],
            "category": ["exact"],
            "is_applicable": ["exact"],
            "compliance_status": ["exact"],
            "priority": ["exact"],
            "owner": ["exact"],
            "status": ["exact"],
        }


class ComplianceAssessmentFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="workflow_state")
    scope = django_filters.UUIDFilter(field_name="scope_id")
    framework = django_filters.UUIDFilter(field_name="frameworks")

    class Meta:
        model = ComplianceAssessment
        fields = {
            "workflow_state": ["exact"],
            "assessor": ["exact"],
            "assessment_start_date": ["gte", "lte"],
            "assessment_end_date": ["gte", "lte"],
        }


class RequirementMappingFilter(django_filters.FilterSet):
    source_framework = django_filters.UUIDFilter(
        field_name="source_requirement__framework_id"
    )
    target_framework = django_filters.UUIDFilter(
        field_name="target_requirement__framework_id"
    )

    class Meta:
        model = RequirementMapping
        fields = {
            "mapping_type": ["exact"],
            "coverage_level": ["exact"],
        }


class ComplianceActionPlanFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(field_name="workflow_state")
    scope = django_filters.UUIDFilter(field_name="scope_id")
    risk = django_filters.UUIDFilter(field_name="risks__id")
    finding = django_filters.UUIDFilter(field_name="findings__id")

    class Meta:
        model = ComplianceActionPlan
        fields = {
            "priority": ["exact"],
            "owner": ["exact"],
            "workflow_state": ["exact"],
        }


class FindingFilter(django_filters.FilterSet):
    """``source`` accepts every :class:`FindingSource`, ``control_test``
    included (RG-CTL-16); ``control_test_run_id`` lists the finding raised from
    one run."""

    source = django_filters.ChoiceFilter(choices=FindingSource.choices)
    finding_type = django_filters.ChoiceFilter(choices=FindingType.choices)
    control_test_run_id = django_filters.UUIDFilter(field_name="control_test_run_id")
    continuity_exercise_id = django_filters.UUIDFilter(field_name="continuity_exercise_id")

    class Meta:
        model = Finding
        fields = {"effectiveness_verdict": ["exact"]}
