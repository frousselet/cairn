# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from continuity.models import (
    ActivationLogEntry,
    BiaEntry,
    BusinessImpactAnalysis,
    ContinuityExercise,
    ContinuityPlan,
    PlanActivation,
    RecoveryStep,
)


@admin.register(BusinessImpactAnalysis)
class BusinessImpactAnalysisAdmin(SimpleHistoryAdmin):
    list_display = ("reference", "name", "owner", "workflow_state", "validated_at")
    list_filter = ("workflow_state",)
    search_fields = ("reference", "name")
    readonly_fields = ("validated_by", "validated_at", "superseded_by", "last_reminded_at")


@admin.register(BiaEntry)
class BiaEntryAdmin(SimpleHistoryAdmin):
    list_display = ("analysis", "activity", "essential_asset", "mtd_hours", "rto_hours", "rpo_hours")
    search_fields = ("analysis__reference", "activity__name", "essential_asset__name")


@admin.register(ContinuityPlan)
class ContinuityPlanAdmin(SimpleHistoryAdmin):
    list_display = ("reference", "name", "plan_type", "owner", "workflow_state", "next_exercise_due")
    list_filter = ("plan_type", "workflow_state")
    search_fields = ("reference", "name")
    readonly_fields = ("approved_by", "approved_at", "last_exercised_on", "next_exercise_due", "last_reminded_at")


@admin.register(RecoveryStep)
class RecoveryStepAdmin(SimpleHistoryAdmin):
    list_display = ("plan", "order", "title", "owner_role", "target_minutes")
    search_fields = ("plan__reference", "title")


@admin.register(ContinuityExercise)
class ContinuityExerciseAdmin(SimpleHistoryAdmin):
    list_display = ("reference", "name", "plan", "exercise_type", "scheduled_on", "outcome", "workflow_state")
    list_filter = ("exercise_type", "outcome", "workflow_state")
    search_fields = ("reference", "name", "plan__name")
    readonly_fields = ("validated_by", "validated_at")


@admin.register(PlanActivation)
class PlanActivationAdmin(SimpleHistoryAdmin):
    """Activations are declared and stood down through the application only."""

    list_display = ("reference", "plan", "incident", "activated_at", "stood_down_at", "workflow_state")
    list_filter = ("workflow_state",)
    search_fields = ("reference", "plan__name")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ActivationLogEntry)
class ActivationLogEntryAdmin(SimpleHistoryAdmin):
    """Log rows : readable, never editable here (RG-BCM-17)."""

    list_display = ("activation", "logged_at", "author", "kind", "text")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False
