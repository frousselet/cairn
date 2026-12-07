# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""DRF serializers for module 9 (training).

``workflow_state`` is never writable (``status`` is read-only); the stamps of a
campaign (``launched_at``, ``closed_at``) and every field of an enrolment are
written by the domain only (RG-TRN-07). A launched campaign refuses a change to
its course or its audience with a 400 naming the field (RG-TRN-05).
"""

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from core.completeness_api import CompletenessSerializerMixin
from core.openapi import DATE, STRING, UUID, array, obj
from documents.api.serializers import (
    _CleanedModelSerializer,
    _edited_instance,
    _refuse_frozen_changes,
    _scoped,
    _user_name,
)
from training.constants import CAMPAIGN_DRAFT, EnrolmentStatus
from training.models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment

#: RG-TRN-05 : what a launched campaign can no longer change.
CAMPAIGN_FROZEN_API_FIELDS = ("course", "audience_users", "audience_groups", "audience_roles")


class TrainingCourseSerializer(CompletenessSerializerMixin, _CleanedModelSerializer):
    status = serializers.CharField(source="workflow_state", read_only=True)
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = TrainingCourse
        fields = [
            "id", "scopes", "reference", "title", "description", "course_type", "delivery", "duration_minutes",
            "provider", "provider_supplier", "validity_months", "pass_mark", "allows_self_attestation",
            "attestation_statement", "owner", "owner_name", "requirements", "policies",
            "status", "tags", "version", "created_by", "created_at", "updated_at", "completeness",
        ]
        read_only_fields = ["id", "reference", "version", "created_by", "created_at", "updated_at"]

    def get_owner_name(self, obj) -> str:
        return _user_name(obj.owner)


class TrainingCourseListSerializer(TrainingCourseSerializer):
    class Meta(TrainingCourseSerializer.Meta):
        fields = [
            "id", "scopes", "reference", "title", "course_type", "delivery", "duration_minutes",
            "validity_months", "pass_mark", "allows_self_attestation", "owner", "owner_name", "status",
            "created_at",
        ]


class CompetencySerializer(CompletenessSerializerMixin, _CleanedModelSerializer):
    status = serializers.CharField(source="workflow_state", read_only=True)
    coverage = serializers.SerializerMethodField()

    class Meta:
        model = Competency
        fields = [
            "id", "scopes", "reference", "name", "description", "required_for_roles", "required_for_groups",
            "satisfied_by", "owner", "coverage", "status", "tags", "version", "created_by", "created_at",
            "updated_at", "completeness",
        ]
        read_only_fields = ["id", "reference", "version", "created_by", "created_at", "updated_at"]

    def get_coverage(self, obj) -> dict:
        """RG-TRN-15 : covered (up to date or expiring) / required persons."""
        covered, required, percent = obj.coverage()
        return {"covered": covered, "required": required, "percent": percent if required else None}


class TrainingCampaignSerializer(CompletenessSerializerMixin, _CleanedModelSerializer):
    status = serializers.CharField(source="workflow_state", read_only=True)
    course_reference = serializers.CharField(source="course.reference", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    counts = serializers.DictField(child=serializers.IntegerField(), read_only=True)
    completion_rate = serializers.IntegerField(read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = TrainingCampaign
        fields = [
            "id", "scopes", "reference", "name", "course", "course_reference", "course_title", "message",
            "due_date", "session_date", "session_end", "location", "trainer",
            "launched_at", "closed_at", "audience_users", "audience_groups", "audience_roles",
            "counts", "completion_rate", "is_overdue",
            "status", "tags", "version", "created_by", "created_at", "updated_at", "completeness",
        ]
        read_only_fields = [
            "id", "reference", "version", "created_by", "created_at", "updated_at", "launched_at", "closed_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields.get("course")
        if field is not None and not field.read_only:
            field.queryset = _scoped(self, TrainingCourse.objects.all())

    def validate(self, attrs):
        instance = _edited_instance(self)
        if instance is not None and instance.workflow_state != CAMPAIGN_DRAFT:
            _refuse_frozen_changes(
                instance, attrs, CAMPAIGN_FROZEN_API_FIELDS,
                _("A launched campaign keeps the course and the audience it was launched with."),
            )
        return super().validate(attrs)

    def create(self, validated_data):
        """RG-TRN-18 : a campaign defaults to its course's scopes."""
        campaign = super().create(validated_data)
        campaign.adopt_course_scopes()
        return campaign


class TrainingCampaignListSerializer(TrainingCampaignSerializer):
    class Meta(TrainingCampaignSerializer.Meta):
        fields = [
            "id", "scopes", "reference", "name", "course", "course_reference", "course_title", "due_date",
            "session_date", "launched_at", "closed_at", "counts", "completion_rate", "is_overdue", "status",
            "created_at",
        ]


class TrainingEnrolmentSerializer(serializers.ModelSerializer):
    """One enrolment. Every field is read-only : the only write paths are the
    ``complete``, ``self-attest`` and ``excuse`` actions (RG-TRN-07)."""

    campaign_reference = serializers.CharField(source="campaign.reference", read_only=True)
    campaign_name = serializers.CharField(source="campaign.name", read_only=True)
    campaign_status = serializers.CharField(source="campaign.workflow_state", read_only=True)
    due_date = serializers.DateField(source="campaign.due_date", read_only=True)
    course_id = serializers.UUIDField(source="campaign.course_id", read_only=True)
    course_title = serializers.CharField(source="campaign.course.title", read_only=True)
    allows_self_attestation = serializers.BooleanField(
        source="campaign.course.allows_self_attestation", read_only=True,
    )
    user_name = serializers.SerializerMethodField()
    recorded_by_name = serializers.SerializerMethodField()
    valid_until = serializers.DateField(read_only=True, allow_null=True)
    statement_to_confirm = serializers.SerializerMethodField()

    class Meta:
        model = TrainingEnrolment
        fields = [
            "id", "campaign", "campaign_reference", "campaign_name", "campaign_status", "due_date",
            "course_id", "course_title", "allows_self_attestation", "user", "user_name", "status",
            "requested_at", "completed_on", "score", "channel", "recorded_by", "recorded_by_name", "recorded_at",
            "statement", "statement_to_confirm", "import_file_name", "import_sha256", "valid_until",
            "excused_at", "excused_by", "excuse_reason",
        ]
        read_only_fields = fields

    def get_user_name(self, obj) -> str:
        return _user_name(obj.user)

    def get_recorded_by_name(self, obj) -> str:
        return _user_name(obj.recorded_by)

    def get_statement_to_confirm(self, obj) -> str | None:
        if obj.status != EnrolmentStatus.PENDING or not obj.campaign.course.allows_self_attestation:
            return None
        return obj.campaign.course.statement_for()


#: The answer of :func:`matrix_payload`, for the OpenAPI schema.
MATRIX_SCHEMA = obj(
    required=("competencies", "people"),
    competencies=array(obj(required=("id", "reference", "name"), id=UUID, reference=STRING, name=STRING)),
    people=array(obj(
        required=("user", "user_name", "email", "cells"),
        user=UUID,
        user_name=STRING,
        email=STRING,
        cells=array(obj(
            required=("competency", "status", "completed_on", "valid_until", "enrolment"),
            competency=UUID,
            status=STRING,
            completed_on={**DATE, "nullable": True},
            valid_until={**DATE, "nullable": True},
            enrolment={**UUID, "nullable": True},
        )),
    )),
)


def matrix_payload(competencies, rows):
    """The matrix as JSON : competencies, then one entry per person."""
    return {
        "competencies": [
            {"id": str(c.pk), "reference": c.reference, "name": c.name} for c in competencies
        ],
        "people": [
            {
                "user": str(row.user.pk),
                "user_name": row.user.display_name,
                "email": row.user.email,
                "cells": [
                    {
                        "competency": str(competency_id),
                        "status": cell.status,
                        "completed_on": cell.completed_on.isoformat() if cell.completed_on else None,
                        "valid_until": cell.valid_until.isoformat() if cell.valid_until else None,
                        "enrolment": str(cell.enrolment.pk) if cell.enrolment else None,
                    }
                    for competency_id, cell in row.cells.items()
                ],
            }
            for row in rows
        ],
    }
