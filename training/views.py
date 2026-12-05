# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Web views of module 9 (training and awareness).

**Registers** (courses, competencies, campaigns) run the house list stack, with
``ListSummaryMixin`` to the left of ``ScopeFilterMixin`` so the rail counts the
whole visible list, and a ``*TableBodyView`` for the HTMX refresh.

**Detail pages** run ``ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
DetailView``. Every state change goes through the generic
``workflow:transition`` endpoint fed by the stepper : the gates and side
effects (campaign launch and closure) live in each model's ``transition_to()``.

**Acts that are not transitions** (add newcomers, record completions, import,
excuse, self-attest) each call the one model or service method that owns them.

**Tenancy** : every object resolved from a URL goes through
``get_scoped_object_or_404``. An enrolment inherits its campaign's scopes
(``scope_parent_lookup``). *My trainings* needs no permission and no scope : it
only ever reads the current user's own rows (RG-TRN-16, RG-TRN-18) and answers
404 for anyone else's.
"""

import base64
import binascii
import csv
import datetime

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.utils.translation import ngettext
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, TemplateView, UpdateView

from accounts.mixins import HistoryUrlMixin, LifecycleStepperMixin, ScopeFilterMixin
from accounts.views import PermissionRequiredMixin
from context.models import Role, Scope
from core.lifecycle import DomainRefusalError, reportable, reportable_states
from core.mixins import (
    AdvancedFilterMixin,
    ColumnPreferenceMixin,
    CompleteOnRecordMixin,
    ConfirmDeleteShellMixin,
    HtmxFormMixin,
    ListSummaryMixin,
    PredefinedFilterMixin,
    SavedFilterMixin,
    SortableListMixin,
    TableBodyPaginatedMixin,
)
from core.scoping import get_scoped_object_or_404
from documents.views import (
    CreatedByMixin,
    ProtectedDeleteMixin,
    UserFormKwargsMixin,
    _average,
    _scoped,
    _state_options,
)

from .constants import (
    CAMPAIGN_RUNNING,
    CAMPAIGN_STATES,
    CATALOGUE_ACTIVE,
    COMPETENCY_STATES,
    COURSE_STATES,
    CompetencyStatus,
    CourseType,
    Delivery,
    EnrolmentChannel,
    EnrolmentStatus,
)
from .forms import (
    CompetencyCreateForm,
    CompetencyForm,
    ExcuseForm,
    ImportForm,
    TrainingCampaignCreateForm,
    TrainingCampaignForm,
    TrainingCourseCreateForm,
    TrainingCourseForm,
)
from .matrix import build_matrix, competencies_of, competency_cells
from .models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment
from .services import APPLIED, import_completions, record_completions

PAGE_SIZE = 50
ACCENT = "training"


def _rate(counts):
    """RG-TRN-11 : completed / (all - excused), as an integer percentage."""
    total = sum(counts.values())
    if not total:
        return None
    denominator = total - counts.get(EnrolmentStatus.EXCUSED, 0)
    return round(100 * counts.get(EnrolmentStatus.COMPLETED, 0) / denominator) if denominator else 0


class PageFormNavMixin:
    """Breadcrumb, Cancel target and accent of the full-page form fallback."""

    page_form_nav = "training:course-list"

    def get_page_form_cancel_url(self):
        obj = getattr(self, "object", None)
        if obj is not None and obj.pk and not obj._state.adding:
            return self.get_success_url()
        return reverse(self.page_form_nav)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if not ctx.get("is_modal"):
            ctx["cancel_url"] = self.get_page_form_cancel_url()
            ctx["form_nav"] = self.page_form_nav
            ctx["form_accent"] = ACCENT
        return ctx


class _ClosedRecordMixin:
    """A retired course or competency is a closed record : nothing is left to
    complete, and no card offers to edit it."""

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.object.is_terminal_state:
            ctx.update({"edit_url": "", "can_edit": False, "completeness": None})
        return ctx


# ══ TrainingCourse ══════════════════════════════════════════

COURSE_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": _state_options(COURSE_STATES)},
    {"param": "type", "field": "course_type", "label": _l("Course type"), "options": CourseType.choices},
    {"param": "delivery", "field": "delivery", "label": _l("Delivery mode"), "options": Delivery.choices},
]
COURSE_TEXT_FILTERS = [
    {"param": "reference", "field": "reference", "label": _l("Reference")},
    {"param": "title", "field": "title", "label": _l("Title")},
]
COURSE_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "title", "label": _l("Title"), "always": True},
    {"key": "type", "label": _l("Course type")},
    {"key": "delivery", "label": _l("Delivery mode")},
    {"key": "validity", "label": _l("Validity")},
    {"key": "owner", "label": _l("Owner")},
    {"key": "status", "label": _l("Status")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]
COURSE_SORTABLE_FIELDS = {
    "reference": "reference",
    "title": "title",
    "type": "course_type",
    "delivery": "delivery",
    "validity": "validity_months",
    "owner": "owner__last_name",
    "status": "workflow_state",
}


class _CourseListMixin:
    model = TrainingCourse
    permission_required = "training.course.read"
    context_object_name = "courses"
    paginate_by = PAGE_SIZE
    sortable_fields = COURSE_SORTABLE_FIELDS
    default_sort = "reference"
    search_fields = ["reference", "title", "description", "provider"]
    filter_groups = COURSE_FILTER_GROUPS
    text_filters = COURSE_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().select_related("owner").prefetch_related("scopes", "tags")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class CourseListView(_CourseListMixin, LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    """The training catalogue (clause 7.2, A.6.3)."""

    columns = COURSE_COLUMNS
    template_name = "training/course_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        base = getattr(self, "_summary_base_qs", None)
        if base is not None:
            base = base.order_by()
            active = reportable(base)
            ctx["list_kpis"] = [
                {"label": _("Active courses"), "value": active.count(), "icon": "mortarboard", "tone": "success"},
                {
                    "label": _("Running campaigns"),
                    "value": TrainingCampaign.objects.filter(course__in=base, workflow_state=CAMPAIGN_RUNNING).count(),
                    "icon": "megaphone", "tone": "info",
                },
                {
                    "label": _("Without validity"), "value": active.filter(validity_months__isnull=True).count(),
                    "icon": "infinity", "tone": "neutral",
                },
            ]
        return ctx


class CourseTableBodyView(_CourseListMixin, LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    template_name = "training/course_table_body.html"


class CourseDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, _ClosedRecordMixin, DetailView,
):
    model = TrainingCourse
    permission_required = "training.course.read"
    template_name = "training/course_detail.html"
    context_object_name = "course"
    edit_url_name = "training:course-update"
    edit_permission = "training.course.update"

    def get_queryset(self):
        return (
            super().get_queryset()
            .select_related("owner", "provider_supplier")
            .prefetch_related("scopes", "tags", "requirements", "policies")
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        course = self.object
        user = self.request.user
        campaigns = list(_scoped(course.campaigns.all(), user).order_by("-created_at"))
        counts = _campaign_counts([c.pk for c in campaigns])
        for campaign in campaigns:
            campaign.rate = _rate(counts.get(campaign.pk, {}))
        ctx.update({
            "campaigns": campaigns,
            "competencies": list(_scoped(course.competencies.all(), user).order_by("reference")),
            "can_launch_campaign": course.workflow_state == CATALOGUE_ACTIVE,
        })
        return ctx


class CourseCreateView(LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin, HtmxFormMixin, UserFormKwargsMixin, CreatedByMixin, CreateView):
    model = TrainingCourse
    permission_required = "training.course.create"
    form_class = TrainingCourseCreateForm
    template_name = "training/form_page.html"
    modal_template_name = "training/course_form_modal.html"
    modal_title_create = _l("New training course")
    modal_title_update = _l("Edit training course")
    land_on_record = True

    def get_success_url(self):
        return reverse("training:course-detail", args=[self.object.pk])


class CourseUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, PageFormNavMixin, HtmxFormMixin, UserFormKwargsMixin, UpdateView):
    model = TrainingCourse
    permission_required = "training.course.update"
    form_class = TrainingCourseForm
    template_name = "training/form_page.html"
    modal_template_name = "training/course_form_modal.html"
    modal_title_create = _l("New training course")
    modal_title_update = _l("Edit training course")
    land_on_record = True

    def get_success_url(self):
        return reverse("training:course-detail", args=[self.object.pk])


class CourseDeleteView(LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin, ScopeFilterMixin, ProtectedDeleteMixin, DeleteView):
    model = TrainingCourse
    permission_required = "training.course.delete"
    template_name = "training/confirm_delete_modal.html"

    def get_success_url(self):
        return reverse("training:course-list")

    def get_refused_url(self):
        return reverse("training:course-detail", args=[self.object.pk])


# ══ Competency ══════════════════════════════════════════════

COMPETENCY_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": _state_options(COMPETENCY_STATES)},
]
COMPETENCY_TEXT_FILTERS = [
    {"param": "reference", "field": "reference", "label": _l("Reference")},
    {"param": "name", "field": "name", "label": _l("Name")},
]
COMPETENCY_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "courses", "label": _l("Satisfied by")},
    {"key": "coverage", "label": _l("Coverage")},
    {"key": "owner", "label": _l("Owner")},
    {"key": "status", "label": _l("Status")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]
COMPETENCY_SORTABLE_FIELDS = {
    "reference": "reference",
    "name": "name",
    "owner": "owner__last_name",
    "status": "workflow_state",
}


class _CompetencyListMixin:
    model = Competency
    permission_required = "training.competency.read"
    context_object_name = "competencies"
    paginate_by = PAGE_SIZE
    sortable_fields = COMPETENCY_SORTABLE_FIELDS
    default_sort = "reference"
    search_fields = ["reference", "name", "description"]
    filter_groups = COMPETENCY_FILTER_GROUPS
    text_filters = COMPETENCY_TEXT_FILTERS

    def get_queryset(self):
        qs = (
            super().get_queryset().select_related("owner")
            .prefetch_related("scopes", "tags", "satisfied_by", "required_for_roles", "required_for_groups")
        )
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        rows = list(ctx.get(self.context_object_name) or [])
        for competency in rows:
            competency.coverage_figures = competency.coverage()
        ctx[self.context_object_name] = rows
        return ctx


class CompetencyListView(_CompetencyListMixin, LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    """What each role must know (clause 7.2 a), and how many hold it."""

    columns = COMPETENCY_COLUMNS
    template_name = "training/competency_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        base = getattr(self, "_summary_base_qs", None)
        if base is not None:
            active = list(reportable(base.order_by()))
            figures = [c.coverage() for c in active]
            average = _average(p for _c, required, p in figures if required)
            ctx["list_kpis"] = [
                {"label": _("Active competencies"), "value": len(active), "icon": "award", "tone": "success"},
                {
                    "label": _("Average coverage"), "value": average,
                    "suffix": "%" if average is not None else None, "icon": "people", "tone": "accent",
                    "url": reverse("training:matrix"),
                },
            ]
        return ctx


class CompetencyTableBodyView(_CompetencyListMixin, LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    template_name = "training/competency_table_body.html"


class CompetencyDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, _ClosedRecordMixin, DetailView,
):
    model = Competency
    permission_required = "training.competency.read"
    template_name = "training/competency_detail.html"
    context_object_name = "competency"
    edit_url_name = "training:competency-update"
    edit_permission = "training.competency.update"

    def get_queryset(self):
        return (
            super().get_queryset()
            .select_related("owner")
            .prefetch_related("scopes", "tags", "satisfied_by", "required_for_roles", "required_for_groups")
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        competency = self.object
        people = list(competency.required_users().order_by("last_name", "first_name", "email"))
        cells = competency_cells([competency], people)
        rows = [(person, cells[(competency.pk, person.pk)]) for person in people]
        covered = sum(1 for _p, cell in rows if cell.covered)
        ctx.update({
            "people_rows": rows,
            "required_count": len(rows),
            "covered_count": covered,
            "coverage": round(100 * covered / len(rows)) if rows else None,
            "expired_count": sum(1 for _p, cell in rows if cell.status == CompetencyStatus.EXPIRED),
            "missing_count": sum(1 for _p, cell in rows if cell.status == CompetencyStatus.MISSING),
        })
        return ctx


class CompetencyCreateView(LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin, HtmxFormMixin, UserFormKwargsMixin, CreatedByMixin, CreateView):
    model = Competency
    permission_required = "training.competency.create"
    form_class = CompetencyCreateForm
    template_name = "training/form_page.html"
    modal_template_name = "training/competency_form_modal.html"
    page_form_nav = "training:competency-list"
    modal_title_create = _l("New competency")
    modal_title_update = _l("Edit competency")
    land_on_record = True

    def get_success_url(self):
        return reverse("training:competency-detail", args=[self.object.pk])


class CompetencyUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, PageFormNavMixin, HtmxFormMixin, UserFormKwargsMixin, UpdateView):
    model = Competency
    permission_required = "training.competency.update"
    form_class = CompetencyForm
    template_name = "training/form_page.html"
    modal_template_name = "training/competency_form_modal.html"
    page_form_nav = "training:competency-list"
    modal_title_create = _l("New competency")
    modal_title_update = _l("Edit competency")
    land_on_record = True

    def get_success_url(self):
        return reverse("training:competency-detail", args=[self.object.pk])


class CompetencyDeleteView(LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin, ScopeFilterMixin, ProtectedDeleteMixin, DeleteView):
    model = Competency
    permission_required = "training.competency.delete"
    template_name = "training/confirm_delete_modal.html"

    def get_success_url(self):
        return reverse("training:competency-list")

    def get_refused_url(self):
        return reverse("training:competency-detail", args=[self.object.pk])


# ══ TrainingCampaign ════════════════════════════════════════


def _campaign_counts(campaign_ids):
    """``{campaign_id: {status: n}}`` in one grouped query."""
    counts = {}
    rows = (
        TrainingEnrolment.objects.filter(campaign_id__in=list(campaign_ids))
        .order_by()
        .values_list("campaign_id", "status")
        .annotate(n=Count("pk"))
    )
    for campaign_id, status, n in rows:
        counts.setdefault(campaign_id, {})[status] = n
    return counts


CAMPAIGN_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": _state_options(CAMPAIGN_STATES)},
]
CAMPAIGN_TEXT_FILTERS = [
    {"param": "reference", "field": "reference", "label": _l("Reference")},
    {"param": "name", "field": "name", "label": _l("Name")},
]
CAMPAIGN_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "course", "label": _l("Training course")},
    {"key": "due_date", "label": _l("Due date")},
    {"key": "audience", "label": _l("Audience")},
    {"key": "rate", "label": _l("Completion rate")},
    {"key": "status", "label": _l("Status")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]
CAMPAIGN_SORTABLE_FIELDS = {
    "reference": "reference",
    "name": "name",
    "course": "course__reference",
    "due_date": "due_date",
    "status": "workflow_state",
}


class _CampaignListMixin:
    model = TrainingCampaign
    permission_required = "training.campaign.read"
    context_object_name = "campaigns"
    paginate_by = PAGE_SIZE
    sortable_fields = CAMPAIGN_SORTABLE_FIELDS
    default_sort = "due_date"
    default_sort_order = "desc"
    search_fields = ["reference", "name", "course__title", "course__reference"]
    filter_groups = CAMPAIGN_FILTER_GROUPS
    text_filters = CAMPAIGN_TEXT_FILTERS

    def get_queryset(self):
        qs = (
            super().get_queryset().select_related("course").prefetch_related("scopes", "tags")
            .annotate(
                audience_count=Count("enrolments", distinct=True),
                completed_count=Count(
                    "enrolments", filter=Q(enrolments__status=EnrolmentStatus.COMPLETED), distinct=True,
                ),
                excused_count=Count(
                    "enrolments", filter=Q(enrolments__status=EnrolmentStatus.EXCUSED), distinct=True,
                ),
            )
        )
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        rows = list(ctx.get(self.context_object_name) or [])
        for c in rows:
            denominator = c.audience_count - c.excused_count
            c.rate = (round(100 * c.completed_count / denominator) if denominator else 0) if c.audience_count else None
        ctx[self.context_object_name] = rows
        return ctx


class CampaignListView(_CampaignListMixin, LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    """Who was asked to follow which course, by when, and how far each campaign got."""

    columns = CAMPAIGN_COLUMNS
    template_name = "training/campaign_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        base = getattr(self, "_summary_base_qs", None)
        if base is not None:
            base = base.order_by()
            running = base.filter(workflow_state=CAMPAIGN_RUNNING)
            counts = _campaign_counts(reportable(base).values_list("pk", flat=True))
            average = _average(_rate(c) for c in counts.values())
            ctx["list_kpis"] = [
                {
                    "label": _("Running campaigns"), "value": running.count(), "icon": "megaphone", "tone": "info",
                    "url": f"{reverse('training:campaign-list')}?status={CAMPAIGN_RUNNING}",
                },
                {
                    "label": _("Past due date"), "value": running.filter(due_date__lt=timezone.localdate()).count(),
                    "icon": "calendar-x", "tone": "danger",
                },
                {
                    "label": _("Pending enrolments"),
                    "value": TrainingEnrolment.objects.filter(
                        campaign__in=running, status=EnrolmentStatus.PENDING,
                    ).count(),
                    "icon": "hourglass-split", "tone": "warning",
                },
                {
                    "label": _("Average completion rate"), "value": average,
                    "suffix": "%" if average is not None else None, "icon": "patch-check", "tone": "accent",
                },
            ]
        return ctx


class CampaignTableBodyView(_CampaignListMixin, LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    template_name = "training/campaign_table_body.html"


ENROLMENT_STATUS_PARAM = "enrolment_status"


class CampaignDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    model = TrainingCampaign
    permission_required = "training.campaign.read"
    template_name = "training/campaign_detail.html"
    context_object_name = "campaign"
    edit_url_name = "training:campaign-update"
    edit_permission = "training.campaign.update"

    def get_queryset(self):
        return (
            super().get_queryset()
            .select_related("course", "trainer")
            .prefetch_related("scopes", "tags", "audience_users", "audience_groups", "audience_roles")
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        campaign = self.object
        counts = campaign.counts
        rows = campaign.enrolments.select_related("user", "excused_by", "recorded_by")
        current = self.request.GET.get(ENROLMENT_STATUS_PARAM, "")
        if current in EnrolmentStatus.values:
            rows = rows.filter(status=current)
        else:
            current = ""
        ctx.update({
            "counts": counts,
            "rate": _rate({k: v for k, v in counts.items() if k != "total"}),
            "enrolment_rows": list(rows),
            "enrolment_filter": current,
            "enrolment_statuses": list(EnrolmentStatus),
            "is_running": campaign.workflow_state == CAMPAIGN_RUNNING,
            "is_draft": campaign.is_deletable,
        })
        if not campaign.is_deletable:
            # A launched campaign is frozen : its audience was resolved at
            # launch (RG-TRN-05). Nothing is left to complete.
            ctx.update({"edit_url": "", "can_edit": False, "completeness": None})
        return ctx


class CampaignCreateView(LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin, HtmxFormMixin, UserFormKwargsMixin, CreatedByMixin, CreateView):
    model = TrainingCampaign
    permission_required = "training.campaign.create"
    form_class = TrainingCampaignCreateForm
    template_name = "training/form_page.html"
    modal_template_name = "training/campaign_form_modal.html"
    page_form_nav = "training:campaign-list"
    modal_title_create = _l("New training campaign")
    modal_title_update = _l("Edit training campaign")
    land_on_record = True

    def get_initial(self):
        initial = super().get_initial()
        pk = self.request.GET.get("course")
        if pk:
            try:
                course = _scoped(TrainingCourse.objects.all(), self.request.user).filter(pk=pk).first()
            except (ValueError, ValidationError):
                course = None
            if course is not None:
                initial.update({"course": course.pk, "name": course.title, "scopes": list(course.scopes.all())})
        return initial

    def get_success_url(self):
        return reverse("training:campaign-detail", args=[self.object.pk])


class CampaignUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, PageFormNavMixin, HtmxFormMixin, UserFormKwargsMixin, UpdateView):
    model = TrainingCampaign
    permission_required = "training.campaign.update"
    form_class = TrainingCampaignForm
    template_name = "training/form_page.html"
    modal_template_name = "training/campaign_form_modal.html"
    page_form_nav = "training:campaign-list"
    modal_title_create = _l("New training campaign")
    modal_title_update = _l("Edit training campaign")
    land_on_record = True

    def get_success_url(self):
        return reverse("training:campaign-detail", args=[self.object.pk])


class CampaignDeleteView(LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin, ScopeFilterMixin, ProtectedDeleteMixin, DeleteView):
    model = TrainingCampaign
    permission_required = "training.campaign.delete"
    template_name = "training/confirm_delete_modal.html"

    def get_success_url(self):
        return reverse("training:campaign-list")

    def get_refused_url(self):
        return reverse("training:campaign-detail", args=[self.object.pk])


class CampaignAddNewcomersView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """RG-TRN-05 : re-resolve the audience of a running campaign, add the missing rows."""

    permission_required = "training.campaign.update"
    http_method_names = ["post"]

    def post(self, request, pk):
        campaign = get_scoped_object_or_404(request.user, TrainingCampaign, pk=pk)
        try:
            rows = campaign.add_newcomers(request.user)
        except DomainRefusalError as exc:
            messages.error(request, str(exc))
        else:
            if rows:
                messages.success(request, ngettext(
                    "%(n)d newcomer added to the campaign.", "%(n)d newcomers added to the campaign.", len(rows),
                ) % {"n": len(rows)})
            else:
                messages.info(request, _("No newcomer : everyone in the audience already has a row."))
        return redirect("training:campaign-detail", pk=campaign.pk)


def _parse_iso_date(value):
    try:
        return datetime.date.fromisoformat((value or "").strip())
    except ValueError:
        return None


class CampaignRecordView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    """RG-TRN-08 : the trainer records completions, one line per pending person."""

    permission_required = "training.campaign.update"
    template_name = "training/campaign_record.html"

    @cached_property
    def campaign(self):
        return get_scoped_object_or_404(self.request.user, TrainingCampaign, pk=self.kwargs["pk"])

    def pending_rows(self):
        return list(self.campaign.enrolments.filter(status=EnrolmentStatus.PENDING).select_related("user"))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update({
            "campaign": self.campaign,
            "rows": kwargs.get("rows") or self.pending_rows(),
            "errors": kwargs.get("errors", []),
            "today": timezone.localdate(),
            "is_running": self.campaign.workflow_state == CAMPAIGN_RUNNING,
        })
        return ctx

    def post(self, request, *args, **kwargs):
        rows = self.pending_rows()
        entries, errors = [], []
        for row in rows:
            if request.POST.get(f"row_{row.pk}") != "on":
                continue
            row.form_date = request.POST.get(f"completed_on_{row.pk}", "")
            row.form_score = request.POST.get(f"score_{row.pk}", "")
            completed_on = _parse_iso_date(row.form_date)
            score = None
            if row.form_score.strip():
                try:
                    score = int(row.form_score)
                except ValueError:
                    errors.append(_("%(name)s : the score is not a number.") % {"name": row.user.display_name})
                    continue
            if completed_on is None:
                errors.append(_("%(name)s : give the completion date.") % {"name": row.user.display_name})
                continue
            entries.append((row, completed_on, score))
        if not entries and not errors:
            errors.append(_("Tick at least one person."))
        if not errors:
            try:
                n = record_completions(self.campaign, request.user, entries, EnrolmentChannel.TRAINER)
            except DomainRefusalError as exc:
                errors.append(str(exc))
            else:
                messages.success(request, ngettext(
                    "%(n)d completion recorded.", "%(n)d completions recorded.", n,
                ) % {"n": n})
                return redirect("training:campaign-detail", pk=self.campaign.pk)
        return self.render_to_response(self.get_context_data(rows=rows, errors=errors))


class CampaignImportView(LoginRequiredMixin, PermissionRequiredMixin, FormView):
    """RG-TRN-12 / -13 : upload, read the dry run, then confirm.

    The confirmation posts the file back (base64, so its SHA-256 is the one of
    the uploaded bytes) : nothing is kept on the server between the two steps.
    """

    permission_required = "training.campaign.update"
    form_class = ImportForm
    template_name = "training/campaign_import.html"

    @cached_property
    def campaign(self):
        return get_scoped_object_or_404(self.request.user, TrainingCampaign, pk=self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["campaign"] = self.campaign
        ctx["is_running"] = self.campaign.workflow_state == CAMPAIGN_RUNNING
        return ctx

    def post(self, request, *args, **kwargs):
        if "confirm" in request.POST:
            return self._confirm(request)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        upload = form.cleaned_data["upload"]
        data = upload.read()
        try:
            report = import_completions(self.campaign, self.request.user, data, file_name=upload.name, dry_run=True)
        except DomainRefusalError as exc:
            form.add_error("upload", str(exc))
            return self.form_invalid(form)
        return self.render_to_response(self.get_context_data(
            form=form, report=report, payload=base64.b64encode(data).decode("ascii"),
            applicable=sum(1 for line in report.lines if line.outcome in APPLIED),
        ))

    def _confirm(self, request):
        try:
            data = base64.b64decode(request.POST.get("payload", ""), validate=True)
        except (binascii.Error, ValueError):
            messages.error(request, _("The file could not be read again. Upload it once more."))
            return redirect("training:campaign-import", pk=self.campaign.pk)
        try:
            report = import_completions(
                self.campaign, request.user, data, file_name=request.POST.get("file_name", ""), dry_run=False,
            )
        except DomainRefusalError as exc:
            messages.error(request, str(exc))
            return redirect("training:campaign-import", pk=self.campaign.pk)
        messages.success(request, ngettext(
            "%(n)d enrolment updated from the file.", "%(n)d enrolments updated from the file.", report.applied,
        ) % {"n": report.applied})
        return redirect("training:campaign-detail", pk=self.campaign.pk)


class EnrolmentExcuseView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, FormView):
    """RG-TRN-07 : excuse a pending person, with a reason."""

    permission_required = "training.campaign.update"
    form_class = ExcuseForm
    template_name = "training/form_page.html"
    modal_template_name = "training/enrolment_excuse_form_modal.html"
    modal_title_create = _l("Excuse from the campaign")

    @cached_property
    def enrolment(self):
        return get_scoped_object_or_404(self.request.user, TrainingEnrolment, pk=self.kwargs["pk"])

    def get_success_url(self):
        return reverse("training:campaign-detail", args=[self.enrolment.campaign_id])

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["enrolment"] = self.enrolment
        if not ctx.get("is_modal"):
            ctx["cancel_url"] = self.get_success_url()
            ctx["form_nav"] = "training:campaign-list"
            ctx["form_accent"] = ACCENT
            ctx["form_parent_label"] = self.enrolment.campaign.reference
            ctx["form_parent_url"] = self.get_success_url()
        return ctx

    def form_valid(self, form):
        try:
            self.enrolment.excuse(self.request.user, form.cleaned_data["reason"])
        except DomainRefusalError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, _("%(name)s was excused.") % {"name": self.enrolment.user.display_name})
        return super().form_valid(form)


# ══ Competency matrix (RG-TRN-14, RG-TRN-15) ═══════════════


class _MatrixMixin:
    permission_required = "training.competency.read"

    def matrix_filters(self):
        user = self.request.user
        params = self.request.GET
        scopes = list(_scoped(Scope.objects.all(), user).order_by("name"))
        roles = list(_scoped(Role.objects.all(), user).order_by("name"))
        scope = next((s for s in scopes if str(s.pk) == params.get("scope")), None)
        role = next((r for r in roles if str(r.pk) == params.get("role")), None)
        status = params.get("status") if params.get("status") in CompetencyStatus.values else ""
        return scopes, roles, scope, role, status

    def matrix(self):
        scopes, roles, scope, role, status = self.matrix_filters()
        competencies = reportable(_scoped(Competency.objects.all(), self.request.user))
        if scope is not None:
            competencies = competencies.filter(scopes=scope)
        competencies = list(competencies.distinct().order_by("reference"))
        rows = build_matrix(competencies, role=role, status=status or None)
        return competencies, rows, scopes, roles, scope, role, status


class MatrixView(_MatrixMixin, LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    template_name = "training/matrix.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        competencies, rows, scopes, roles, scope, role, status = self.matrix()
        cells = [cell for row in rows for cell in row.cells.values()]
        for row in rows:
            row.line = [row.cells.get(c.pk) for c in competencies]
        ctx.update({
            "competencies": competencies,
            "rows": rows,
            "scopes": scopes,
            "roles": roles,
            "statuses": list(CompetencyStatus),
            "current_scope": str(scope.pk) if scope else "",
            "current_role": str(role.pk) if role else "",
            "current_status": status,
            "export_query": self.request.GET.urlencode(),
            "up_to_date_count": sum(1 for c in cells if c.status == CompetencyStatus.UP_TO_DATE),
            "expiring_count": sum(1 for c in cells if c.status == CompetencyStatus.EXPIRING),
            "expired_count": sum(1 for c in cells if c.status == CompetencyStatus.EXPIRED),
            "missing_count": sum(1 for c in cells if c.status == CompetencyStatus.MISSING),
        })
        return ctx


def csv_safe(value):
    """§9.2 : a cell starting with ``=``, ``+``, ``-`` or ``@`` is prefixed so a
    spreadsheet never reads it as a formula."""
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


class MatrixExportView(_MatrixMixin, LoginRequiredMixin, PermissionRequiredMixin, View):
    def get(self, request):
        competencies, rows, *_rest = self.matrix()
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="competency-matrix.csv"'
        response.write("﻿")
        writer = csv.writer(response)
        writer.writerow([_("Person"), _("Email")] + [csv_safe(f"{c.reference} {c.name}") for c in competencies])
        labels = dict(CompetencyStatus.choices)
        for row in rows:
            line = [csv_safe(row.user.display_name), csv_safe(row.user.email)]
            for competency in competencies:
                cell = row.cells.get(competency.pk)
                if cell is None:
                    line.append("")
                else:
                    text = str(labels[cell.status])
                    if cell.valid_until:
                        text += f" ({cell.valid_until.isoformat()})"
                    line.append(csv_safe(text))
            writer.writerow(line)
        return response


# ══ My trainings : the current user's own rows ═════════════


def _own_rows(user):
    """The current user's enrolments, and only theirs (RG-TRN-16). No scope filter."""
    return TrainingEnrolment.objects.filter(user=user).select_related("campaign", "campaign__course")


class MyTrainingsView(LoginRequiredMixin, TemplateView):
    template_name = "training/my_trainings.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        rows = _own_rows(user)
        pending = list(
            rows.filter(status=EnrolmentStatus.PENDING, campaign__workflow_state=CAMPAIGN_RUNNING)
            .order_by("campaign__due_date", "requested_at")
        )
        history = list(rows.exclude(status=EnrolmentStatus.PENDING).order_by("-completed_on", "-requested_at"))
        competencies = competencies_of(
            user,
            Competency.objects.filter(workflow_state__in=reportable_states(Competency))
            .prefetch_related("required_for_roles", "required_for_groups", "satisfied_by"),
        )
        today = timezone.localdate()
        ctx.update({
            "pending": pending,
            "history": history,
            "competencies": competencies,
            "overdue_count": sum(1 for r in pending if r.campaign.due_date < today),
            "up_to_date_count": sum(1 for _c, cell in competencies if cell.covered),
            "to_renew_count": sum(
                1 for _c, cell in competencies
                if cell.status in (CompetencyStatus.EXPIRING, CompetencyStatus.EXPIRED, CompetencyStatus.MISSING)
            ),
            "today": today,
        })
        return ctx


class SelfAttestView(LoginRequiredMixin, View):
    """RG-TRN-08 : the addressee declares the training completed."""

    http_method_names = ["post"]

    def post(self, request, pk):
        row = _own_rows(request.user).filter(pk=pk).first()
        if row is None:
            raise Http404
        try:
            row.self_attest(request.user)
        except DomainRefusalError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, _("Thank you : your completion of %(title)s is recorded.") % {
                "title": row.campaign.course.title,
            })
        return redirect("training:my-trainings")
