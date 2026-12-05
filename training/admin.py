# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from training.models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment


@admin.register(TrainingCourse)
class TrainingCourseAdmin(SimpleHistoryAdmin):
    list_display = ("reference", "title", "course_type", "delivery", "validity_months", "workflow_state")
    list_filter = ("course_type", "delivery", "workflow_state")
    search_fields = ("reference", "title")


@admin.register(Competency)
class CompetencyAdmin(SimpleHistoryAdmin):
    list_display = ("reference", "name", "owner", "workflow_state")
    list_filter = ("workflow_state",)
    search_fields = ("reference", "name")


@admin.register(TrainingCampaign)
class TrainingCampaignAdmin(SimpleHistoryAdmin):
    list_display = ("reference", "name", "course", "due_date", "workflow_state")
    list_filter = ("workflow_state",)
    search_fields = ("reference", "name")


@admin.register(TrainingEnrolment)
class TrainingEnrolmentAdmin(SimpleHistoryAdmin):
    """Evidence rows : readable, never editable here (RG-TRN-07)."""

    list_display = ("campaign", "user", "status", "completed_on", "score", "channel")
    list_filter = ("status", "channel")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False
