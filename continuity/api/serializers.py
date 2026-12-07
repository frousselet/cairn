# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""DRF serializers for module 10 (business continuity), README §5.

Rules that hold across the file :

**`workflow_state` is never writable.** Every entity exposes it as
``status``; a state change is a transition through the model's
``transition_to()``, where the gates and side effects live (RG-BCM-05, -06,
-09, -11, -13, -18).

**A record past its draft is not edited.** An analysis (RG-BCM-04), a plan
(RG-BCM-08) and the results of an exercise (RG-BCM-12) are changed while they
are a draft : a write that would change them afterwards is answered with a
400 carrying the reason, as the web form freezes them. Entries and steps are
refused by their own ``save()`` outside the draft of their parent.

**Links are governed.** Each relation only accepts targets in a linkable step
plus the ones already linked (``linkable_or_linked()``, RG-BCM-20); the
scopes are applied by ``restrict_serializer_relations`` on every viewset.

**Derived values are read-only** : the validation and approval stamps, the
next exercise date, the feasibility (RG-BCM-10), ``objective_met``
(RG-BCM-14) and the stand-down figures (RG-BCM-18).
"""

import copy

from django.apps import apps
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from rest_framework.settings import api_settings

from continuity.constants import BIA_DRAFT, PLAN_DRAFT
from continuity.models import (
    ActivationLogEntry,
    BiaEntry,
    BusinessImpactAnalysis,
    ContinuityExercise,
    ContinuityPlan,
    PlanActivation,
    RecoveryStep,
)
from core.completeness_api import CompletenessSerializerMixin
from core.lifecycle import linkable_or_linked

ANALYSIS_FROZEN_MESSAGE = _("An analysis is edited while it is a draft : send it back to change it.")
PLAN_FROZEN_MESSAGE = _("A plan is edited while it is a draft : revise it first.")
EXERCISE_FROZEN_MESSAGE = _("The results of a conducted exercise are frozen.")

#: The links of a plan (README §1.3), governed by ``linkable_or_linked``.
PLAN_LINKS = ("activities", "essential_assets", "support_assets", "sites", "requirements", "document")
#: The links of an entry : its target and its dependencies (RG-BCM-01).
ENTRY_LINKS = ("activity", "essential_asset", "support_assets", "suppliers", "sites")


def _drf_errors(exc):
    """Translate a Django ``ValidationError`` into DRF's error shape."""
    if hasattr(exc, "message_dict"):
        errors = dict(exc.message_dict)
        non_field = errors.pop("__all__", None)
        if non_field:
            errors[api_settings.NON_FIELD_ERRORS_KEY] = non_field
        return errors
    return {api_settings.NON_FIELD_ERRORS_KEY: list(exc.messages)}


def _edited_instance(serializer):
    instance = serializer.instance
    return instance if isinstance(instance, models.Model) else None


def _user_name(user):
    return user.display_name if user is not None else ""


def _govern_links(serializer, names):
    """Offer the linkable targets plus those the record already holds."""
    instance = _edited_instance(serializer)
    for name in names:
        field = serializer.fields.get(name)
        if field is None or field.read_only:
            continue
        relation = getattr(field, "child_relation", field)
        model_field = serializer.Meta.model._meta.get_field(name)
        target = apps.get_model(model_field.related_model._meta.label)
        linked = None
        if instance is not None:
            if model_field.many_to_many:
                linked = getattr(instance, name).all()
            else:
                value = getattr(instance, f"{name}_id", None)
                linked = target._default_manager.filter(pk=value) if value else None
        relation.queryset = linkable_or_linked(target._default_manager.all(), linked)


def _refuse_changes(serializer, attrs, frozen, message):
    """A 400 naming each field the write would change on a frozen record."""
    instance = _edited_instance(serializer)
    if instance is None or not frozen(instance):
        return
    errors = {}
    for name, value in attrs.items():
        field = instance._meta.get_field(name)
        if field.many_to_many:
            current = {obj.pk for obj in getattr(instance, name).all()}
            changed = current != {obj.pk for obj in value}
        else:
            changed = getattr(instance, name) != value
        if changed and name != "tags":
            errors[name] = [message]
    if errors:
        raise serializers.ValidationError(errors)


class _CleanedModelSerializer(serializers.ModelSerializer):
    """Run the model's own ``clean()`` during validation, on a candidate built
    in memory from the non-M2M data, so its refusals come back as field
    errors (RTO above MTD, a decreasing impact series, an inactive plan)."""

    def validate(self, attrs):
        attrs = super().validate(attrs)
        model = self.Meta.model
        many_to_many = {field.name for field in model._meta.many_to_many}
        data = {key: value for key, value in attrs.items() if key not in many_to_many}
        instance = _edited_instance(self)
        if instance is None:
            candidate = model(**data)
        else:
            candidate = copy.copy(instance)
            for key, value in data.items():
                setattr(candidate, key, value)
        try:
            candidate.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(_drf_errors(exc)) from exc
        return attrs


# --- Business impact analysis ------------------------------------------------


class BiaEntrySerializer(_CleanedModelSerializer):
    """One entry of an analysis (RG-BCM-01 to -04). ``impacts`` is
    ``{"<category>": [score per time window]}``, scores 1 to 4."""

    analysis_reference = serializers.CharField(source="analysis.reference", read_only=True)
    target_kind = serializers.CharField(read_only=True)
    target_name = serializers.SerializerMethodField()
    worst_impact = serializers.IntegerField(read_only=True, allow_null=True)
    suggested_mtd_hours = serializers.SerializerMethodField()
    is_complete = serializers.BooleanField(read_only=True)
    is_critical = serializers.BooleanField(read_only=True)

    class Meta:
        model = BiaEntry
        fields = [
            "id", "analysis", "analysis_reference", "activity", "essential_asset", "target_kind", "target_name",
            "impacts", "worst_impact", "suggested_mtd_hours", "mtd_hours", "rto_hours", "rpo_hours",
            "minimum_service_level", "peak_periods", "support_assets", "suppliers", "sites", "notes", "order",
            "is_complete", "is_critical", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _govern_links(self, ENTRY_LINKS)
        if _edited_instance(self) is not None and "analysis" in self.fields:
            # An entry stays in its analysis : its figures belong to that review.
            self.fields["analysis"].read_only = True

    def get_target_name(self, obj) -> str:
        target = obj.target
        return str(target) if target is not None else ""

    def get_suggested_mtd_hours(self, obj) -> float | None:
        value = obj.suggested_mtd_hours
        return float(value) if value is not None else None


class BusinessImpactAnalysisSerializer(CompletenessSerializerMixin, _CleanedModelSerializer):
    status = serializers.CharField(source="workflow_state", read_only=True)
    owner_name = serializers.SerializerMethodField()
    entry_count = serializers.SerializerMethodField()
    critical_entry_count = serializers.SerializerMethodField()
    next_review_date = serializers.DateField(read_only=True, allow_null=True)
    is_review_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = BusinessImpactAnalysis
        fields = [
            "id", "scopes", "reference", "name", "description", "owner", "owner_name", "time_windows",
            "review_frequency_months", "entry_count", "critical_entry_count", "validated_by", "validated_at",
            "next_review_date", "is_review_overdue", "superseded_by",
            "status", "tags", "version", "created_by", "created_at", "updated_at", "completeness",
        ]
        read_only_fields = [
            "id", "reference", "version", "created_by", "created_at", "updated_at",
            # RG-BCM-05 / RG-BCM-06 : stamped by the validation.
            "validated_by", "validated_at", "superseded_by",
        ]

    def validate(self, attrs):
        _refuse_changes(self, attrs, lambda a: a.workflow_state != BIA_DRAFT, ANALYSIS_FROZEN_MESSAGE)
        return super().validate(attrs)

    def get_owner_name(self, obj) -> str:
        return _user_name(obj.owner)

    def get_entry_count(self, obj) -> int:
        annotated = getattr(obj, "entry_count", None)
        return annotated if annotated is not None else obj.entries.count()

    def get_critical_entry_count(self, obj) -> int:
        return len(obj.critical_entries)


class BusinessImpactAnalysisListSerializer(BusinessImpactAnalysisSerializer):
    class Meta(BusinessImpactAnalysisSerializer.Meta):
        fields = [
            "id", "scopes", "reference", "name", "owner", "owner_name", "entry_count", "validated_at",
            "next_review_date", "is_review_overdue", "status", "created_at",
        ]
        read_only_fields = fields


# --- Continuity plan ---------------------------------------------------------


class RecoveryStepSerializer(_CleanedModelSerializer):
    plan_reference = serializers.CharField(source="plan.reference", read_only=True)
    owner_role_name = serializers.CharField(source="owner_role.name", read_only=True)

    class Meta:
        model = RecoveryStep
        fields = [
            "id", "plan", "plan_reference", "order", "title", "description", "owner_role", "owner_role_name",
            "target_minutes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        extra_kwargs = {"order": {"required": False}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if _edited_instance(self) is not None and "plan" in self.fields:
            self.fields["plan"].read_only = True


class ContinuityPlanSerializer(CompletenessSerializerMixin, _CleanedModelSerializer):
    status = serializers.CharField(source="workflow_state", read_only=True)
    owner_name = serializers.SerializerMethodField()
    recovery_minutes = serializers.IntegerField(read_only=True, allow_null=True)
    smallest_covered_rto_hours = serializers.SerializerMethodField()
    rto_not_met = serializers.BooleanField(read_only=True)
    is_exercise_overdue = serializers.BooleanField(read_only=True)
    active_activation = serializers.SerializerMethodField()
    steps = RecoveryStepSerializer(many=True, read_only=True)

    class Meta:
        model = ContinuityPlan
        fields = [
            "id", "scopes", "reference", "name", "plan_type", "owner", "owner_name", "strategy",
            "activation_criteria", "activities", "essential_assets", "support_assets", "sites", "requirements",
            "document", "exercise_frequency_months", "approved_by", "approved_at", "last_exercised_on",
            "next_exercise_due", "is_exercise_overdue", "recovery_minutes", "smallest_covered_rto_hours",
            "rto_not_met", "active_activation", "steps",
            "status", "tags", "version", "created_by", "created_at", "updated_at", "completeness",
        ]
        read_only_fields = [
            "id", "reference", "version", "created_by", "created_at", "updated_at",
            # RG-BCM-09 / RG-BCM-13 : stamped and derived by the domain.
            "approved_by", "approved_at", "last_exercised_on", "next_exercise_due",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _govern_links(self, PLAN_LINKS)

    def validate(self, attrs):
        # The exercise frequency stays editable on an active plan : it only
        # moves the next exercise date (RG-BCM-13).
        guarded = {key: value for key, value in attrs.items() if key != "exercise_frequency_months"}
        _refuse_changes(self, guarded, lambda p: p.workflow_state != PLAN_DRAFT, PLAN_FROZEN_MESSAGE)
        return super().validate(attrs)

    def get_owner_name(self, obj) -> str:
        return _user_name(obj.owner)

    def get_smallest_covered_rto_hours(self, obj) -> float | None:
        value = obj.smallest_covered_rto_hours
        return float(value) if value is not None else None

    def get_active_activation(self, obj) -> dict | None:
        activation = obj.active_activation
        if activation is None:
            return None
        return {"id": str(activation.pk), "reference": activation.reference}


class ContinuityPlanListSerializer(ContinuityPlanSerializer):
    class Meta(ContinuityPlanSerializer.Meta):
        fields = [
            "id", "scopes", "reference", "name", "plan_type", "owner", "owner_name", "next_exercise_due",
            "is_exercise_overdue", "recovery_minutes", "rto_not_met", "status", "created_at",
        ]
        read_only_fields = fields


# --- Exercise ----------------------------------------------------------------


class ContinuityExerciseSerializer(CompletenessSerializerMixin, _CleanedModelSerializer):
    status = serializers.CharField(source="workflow_state", read_only=True)
    plan_reference = serializers.CharField(source="plan.reference", read_only=True)
    facilitator_name = serializers.SerializerMethodField()
    is_frozen = serializers.BooleanField(read_only=True)
    objective_met = serializers.BooleanField(read_only=True, allow_null=True)
    needs_finding = serializers.BooleanField(read_only=True)
    finding = serializers.SerializerMethodField()

    class Meta:
        model = ContinuityExercise
        fields = [
            "id", "reference", "plan", "plan_reference", "name", "exercise_type", "scheduled_on", "facilitator",
            "facilitator_name", "participants", "scenario", "objectives", "conducted_on",
            "achieved_recovery_minutes", "outcome", "lessons_learned", "objective_met", "is_frozen",
            "needs_finding", "finding", "validated_by", "validated_at",
            "status", "tags", "version", "created_by", "created_at", "updated_at", "completeness",
        ]
        read_only_fields = [
            "id", "reference", "version", "created_by", "created_at", "updated_at",
            # RG-BCM-13 : stamped by the validation.
            "validated_by", "validated_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if _edited_instance(self) is not None and "plan" in self.fields:
            self.fields["plan"].read_only = True

    def validate(self, attrs):
        frozen = {"conducted_on", "achieved_recovery_minutes", "outcome", "lessons_learned"}
        _refuse_changes(
            self, {k: v for k, v in attrs.items() if k in frozen}, lambda e: e.is_frozen, EXERCISE_FROZEN_MESSAGE,
        )
        return super().validate(attrs)

    def get_facilitator_name(self, obj) -> str:
        return _user_name(obj.facilitator)

    def get_finding(self, obj) -> dict | None:
        finding = obj.findings.first()
        if finding is None:
            return None
        return {"id": str(finding.pk), "reference": finding.reference, "finding_type": finding.finding_type}


class ContinuityExerciseListSerializer(ContinuityExerciseSerializer):
    class Meta(ContinuityExerciseSerializer.Meta):
        fields = [
            "id", "reference", "plan", "plan_reference", "name", "exercise_type", "scheduled_on",
            "conducted_on", "outcome", "objective_met", "status", "created_at",
        ]
        read_only_fields = fields


# --- Activation --------------------------------------------------------------


class ActivationLogEntrySerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    step_title = serializers.CharField(source="step.title", read_only=True, default="")

    class Meta:
        model = ActivationLogEntry
        fields = ["id", "logged_at", "author", "author_name", "kind", "text", "step", "step_title"]
        read_only_fields = fields

    def get_author_name(self, obj) -> str:
        return _user_name(obj.author)


class PlanActivationSerializer(serializers.ModelSerializer):
    """An activation is declared through ``POST`` (``plan``, ``reason``,
    optional ``incident``) and then only moves through its transitions."""

    status = serializers.CharField(source="workflow_state", read_only=True)
    plan_reference = serializers.CharField(source="plan.reference", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    incident_reference = serializers.CharField(source="incident.reference", read_only=True, default=None)
    activated_by_name = serializers.SerializerMethodField()
    stood_down_by_name = serializers.SerializerMethodField()
    elapsed_minutes = serializers.IntegerField(read_only=True)

    class Meta:
        model = PlanActivation
        fields = [
            "id", "reference", "plan", "plan_reference", "plan_name", "incident", "incident_reference", "reason",
            "activated_at", "activated_by", "activated_by_name", "stood_down_at", "stood_down_by",
            "stood_down_by_name", "achieved_recovery_minutes", "elapsed_minutes",
            "status", "tags", "version", "created_by", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "reference", "version", "created_by", "created_at", "updated_at",
            # RG-BCM-16 / RG-BCM-18 : stamped by the declaration and the stand-down.
            "activated_at", "activated_by", "stood_down_at", "stood_down_by", "achieved_recovery_minutes",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if _edited_instance(self) is not None:
            for name in ("plan", "incident", "reason"):
                if name in self.fields:
                    self.fields[name].read_only = True

    def get_activated_by_name(self, obj) -> str:
        return _user_name(obj.activated_by)

    def get_stood_down_by_name(self, obj) -> str:
        return _user_name(obj.stood_down_by)
