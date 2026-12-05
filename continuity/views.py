# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Web views of module 10 (business continuity).

**Registers** (analyses, plans, exercises, activations) run the house list
stack, with ``ListSummaryMixin`` to the left of ``ScopeFilterMixin`` so the
rail counts the whole visible list. The list view itself answers the HTMX
refresh of ``#item-table-body``.

**Detail pages** run ``ScopeFilterMixin, HistoryUrlMixin,
LifecycleStepperMixin, DetailView``. Every state change goes through the
generic ``workflow:transition`` endpoint fed by the lifecycle bar : the gates
and side effects (asset figures, supersession, approval stamps, exercise
dates, activation log and stand-down stamps) live in each model's
``transition_to()``.

**Acts that are not transitions** (an entry, a step, its order, an
activation, a log line, a finding) each call the one model method or service
that owns them.

**Tenancy** : every record named by the URL is fetched with
``get_scoped_object_or_404``; entries, steps, exercises, activations and log
lines inherit their parent's scopes (``scope_parent_lookup``).
"""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.db.models import Count, ProtectedError
from django.http import HttpResponse
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, UpdateView

from accounts.mixins import HistoryUrlMixin, LifecycleStepperMixin, ScopeFilterMixin
from accounts.views import PermissionRequiredMixin
from context.models import Scope
from core.lifecycle import DomainRefusalError, LifecycleProtectedError, reportable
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
    is_drawer_request,
)
from core.scoping import get_scoped_object_or_404, restrict_form_relations, scoped_queryset

from .constants import (
    ACTIVATION_ACTIVE,
    ACTIVATION_STATES,
    BIA_DRAFT,
    BIA_STATES,
    BIA_VALIDATED,
    EXERCISE_PLANNED,
    EXERCISE_STATES,
    PLAN_ACTIVE,
    PLAN_DRAFT,
    PLAN_STATES,
    ExerciseOutcome,
    ExerciseType,
    ImpactCategory,
    LogEntryKind,
    PlanType,
)
from .forms import (
    ActivationForm,
    AnalysisCreateForm,
    AnalysisForm,
    BiaEntryCreateForm,
    BiaEntryForm,
    BiaImpactForm,
    ExerciseCreateForm,
    ExerciseForm,
    LogEntryForm,
    PlanCreateForm,
    PlanForm,
    RaiseFindingForm,
    RecoveryStepForm,
)
from .models import (
    BiaEntry,
    BusinessImpactAnalysis,
    ContinuityExercise,
    ContinuityPlan,
    PlanActivation,
    RecoveryStep,
)
from .models.plan import move_step
from .services import activate_plan, add_log_entry

PAGE_SIZE = 50


# ── Shared helpers ─────────────────────────────────────────


def _state_options(states):
    return [(code, label) for code, label, *_flags in states]


def _done(request, url):
    """After an act : a drawer gets a 204 + HX-Redirect, a page a redirect."""
    if is_drawer_request(request):
        return HttpResponse(status=204, headers={"HX-Redirect": url})
    return redirect(url)


def _users_with(related_name):
    User = get_user_model()
    return User.objects.filter(**{f"{related_name}__isnull": False}).distinct().order_by("last_name", "first_name")


def _scope_options(user):
    return [(str(s.pk), s.name) for s in scoped_queryset(user, Scope.objects.all()).order_by("name")]


class UserFormKwargsMixin:
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class CreatedByMixin:
    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class GuardedFormMixin:
    """A frozen form re-renders with its note; a model refusal becomes a form error."""

    def form_valid(self, form):
        if getattr(form, "frozen_note", None):
            form.add_error(None, form.frozen_note)
            return self.form_invalid(form)
        try:
            return super().form_valid(form)
        except (ValidationError, LifecycleProtectedError, DomainRefusalError) as exc:
            form.add_error(None, exc.messages if isinstance(exc, ValidationError) else str(exc))
            return self.form_invalid(form)


class ProtectedDeleteMixin:
    """A lifecycle, ``PROTECT`` or draft-only refusal becomes a message, not a 500."""

    def form_valid(self, form):
        self.object = self.get_object()
        success_url = self.get_success_url()
        try:
            self.object.delete()
        except LifecycleProtectedError as exc:
            messages.error(self.request, str(exc))
            success_url = self.get_refused_url()
        except ProtectedError:
            messages.error(self.request, _("This element is still referenced and cannot be deleted."))
            success_url = self.get_refused_url()
        if self.request.headers.get("HX-Request") == "true":
            return HttpResponse(status=204, headers={"HX-Redirect": success_url})
        return redirect(success_url)

    def get_refused_url(self):
        return self.get_success_url()


class PageFormNavMixin:
    """Breadcrumb, Cancel target and accent of the full-page form fallback."""

    page_form_nav = "continuity:plan-list"

    def get_form_parent(self):
        return None

    def get_page_form_cancel_url(self):
        obj = getattr(self, "object", None)
        if obj is not None and obj.pk and not obj._state.adding and hasattr(obj, "get_absolute_url"):
            return obj.get_absolute_url()
        parent = self.get_form_parent()
        return parent.get_absolute_url() if parent is not None else reverse(self.page_form_nav)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if not ctx.get("is_modal"):
            ctx["cancel_url"] = self.get_page_form_cancel_url()
            ctx["form_nav"] = self.page_form_nav
            ctx["form_accent"] = "continuity"
            parent = self.get_form_parent()
            if parent is not None:
                ctx["form_parent_label"] = getattr(parent, "reference", str(parent))
                ctx["form_parent_url"] = parent.get_absolute_url()
        return ctx


class TableBodyRefreshMixin:
    """Answer the HTMX refresh of ``#item-table-body`` from the list view itself."""

    table_body_template_name = None

    def _is_table_refresh(self):
        headers = self.request.headers
        return (
            headers.get("HX-Request") == "true"
            and headers.get("HX-Boosted") != "true"
            and headers.get("HX-Target") == "item-table-body"
        )

    def render_to_response(self, context, **response_kwargs):
        if self._is_table_refresh():
            rows = render_to_string(self.table_body_template_name, context, request=self.request)
            pager = render_to_string("includes/pagination.html", {**context, "oob": True}, request=self.request)
            return HttpResponse(rows + pager)
        return super().render_to_response(context, **response_kwargs)


class _FilteredListMixin:
    paginate_by = PAGE_SIZE

    def get_queryset(self):
        qs = self.filter_queryset_predefined(super().get_queryset())
        return self.filter_queryset_advanced(qs).distinct()


_LIST_BASES = (
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyRefreshMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin,
)
_DETAIL_BASES = (
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin,
)
_TEXT_FILTERS = [
    {"param": "reference", "field": "reference", "label": _l("Reference")},
    {"param": "name", "field": "name", "label": _l("Name")},
]


def _frozen_context(ctx):
    """A record past its draft is completed no more : no card offers to edit it."""
    ctx.update({"edit_url": "", "can_edit": False, "completeness": None})
    return ctx


# ══ Business impact analyses ════════════════════════════════


class AnalysisListView(_FilteredListMixin, *_LIST_BASES, ListView):
    """The register of business impact analyses (ISO 22301 clause 8.2.2)."""

    model = BusinessImpactAnalysis
    permission_required = "continuity.bia.read"
    context_object_name = "analyses"
    template_name = "continuity/analysis_list.html"
    table_body_template_name = "continuity/analysis_table_body.html"
    sortable_fields = {
        "reference": "reference", "name": "name", "owner": "owner__last_name",
        "status": "workflow_state", "entries": "entry_count", "validated_at": "validated_at",
    }
    default_sort = "validated_at"
    default_sort_order = "desc"
    search_fields = ["reference", "name", "description"]
    text_filters = _TEXT_FILTERS
    columns = [
        {"key": "reference", "label": _l("Ref."), "always": True},
        {"key": "name", "label": _l("Name"), "always": True},
        {"key": "owner", "label": _l("Owner")},
        {"key": "entries", "label": _l("Entries")},
        {"key": "validated_at", "label": _l("Validated at")},
        {"key": "status", "label": _l("Status")},
        {"key": "actions", "label": _l("Actions"), "always": True},
    ]

    @cached_property
    def filter_groups(self):
        owners = _users_with("owned_impact_analyses")
        return [
            {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": _state_options(BIA_STATES)},
            {"param": "owner", "field": "owner", "label": _l("Owner"), "options": [(str(u.pk), u.display_name) for u in owners]},
            {"param": "scope", "field": "scopes", "label": _l("Scope"), "options": _scope_options(self.request.user)},
        ]

    def get_queryset(self):
        return super().get_queryset().select_related("owner").annotate(
            entry_count=Count("entries", distinct=True),
        ).prefetch_related("scopes")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        base = getattr(self, "_summary_base_qs", None)
        if base is not None:
            base = base.order_by()
            validated = base.filter(workflow_state=BIA_VALIDATED)
            list_url = reverse("continuity:analysis-list")
            overdue = [a for a in validated if a.is_review_overdue]
            critical = BiaEntry.objects.filter(analysis__in=validated.values("pk"), mtd_hours__lte=24).count()
            ctx["list_kpis"] = [
                {"label": _("Validated analyses"), "value": validated.count(), "icon": "patch-check", "tone": "success",
                 "url": f"{list_url}?status={BIA_VALIDATED}"},
                {"label": _("Critical entries"), "value": critical, "icon": "exclamation-triangle", "tone": "danger"},
                {"label": _("Review overdue"), "value": len(overdue), "icon": "calendar-x", "tone": "warning"},
            ]
        return ctx


class AnalysisDetailView(*_DETAIL_BASES, DetailView):
    model = BusinessImpactAnalysis
    permission_required = "continuity.bia.read"
    template_name = "continuity/analysis_detail.html"
    context_object_name = "analysis"
    edit_url_name = "continuity:analysis-update"
    edit_permission = "continuity.bia.update"

    def get_queryset(self):
        return super().get_queryset().select_related("owner", "validated_by", "superseded_by").prefetch_related(
            "scopes", "tags",
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        analysis = self.object
        entries = list(
            analysis.entries.select_related("activity", "essential_asset", "analysis")
            .prefetch_related("support_assets", "suppliers", "sites")
        )
        windows = analysis.window_labels
        for entry in entries:
            scores = entry.scores()
            entry.grid = [
                {"label": category.label, "scores": scores[category.value]} for category in ImpactCategory
            ]
        ctx.update({
            "entries": entries,
            "windows": windows,
            "is_draft": analysis.workflow_state == BIA_DRAFT,
            "critical_count": sum(1 for e in entries if e.is_critical),
        })
        if analysis.workflow_state != BIA_DRAFT:
            _frozen_context(ctx)
        return ctx


class AnalysisCreateView(LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin, HtmxFormMixin,
                         UserFormKwargsMixin, CreatedByMixin, CreateView):
    model = BusinessImpactAnalysis
    permission_required = "continuity.bia.create"
    form_class = AnalysisCreateForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/analysis_form_modal.html"
    modal_title_create = _l("New impact analysis")
    modal_title_update = _l("Edit impact analysis")
    page_form_nav = "continuity:analysis-list"
    land_on_record = True

    def get_success_url(self):
        return self.object.get_absolute_url()


class AnalysisUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, PageFormNavMixin,
                         HtmxFormMixin, UserFormKwargsMixin, GuardedFormMixin, UpdateView):
    model = BusinessImpactAnalysis
    permission_required = "continuity.bia.update"
    form_class = AnalysisForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/analysis_form_modal.html"
    modal_title_create = _l("New impact analysis")
    modal_title_update = _l("Edit impact analysis")
    page_form_nav = "continuity:analysis-list"
    land_on_record = True

    def get_success_url(self):
        return self.object.get_absolute_url()


class AnalysisDeleteView(LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin, ScopeFilterMixin,
                         ProtectedDeleteMixin, DeleteView):
    """Only a draft analysis is deletable, with its entries."""

    model = BusinessImpactAnalysis
    permission_required = "continuity.bia.delete"
    template_name = "continuity/confirm_delete_modal.html"

    def get_success_url(self):
        return reverse("continuity:analysis-list")

    def get_refused_url(self):
        return self.object.get_absolute_url()


# ── Entries ─────────────────────────────────────────────────


class _EntryParentMixin:
    @cached_property
    def analysis(self):
        return get_scoped_object_or_404(self.request.user, BusinessImpactAnalysis, pk=self.kwargs["analysis_pk"])

    def get_form_parent(self):
        return self.analysis


class BiaEntryCreateView(_EntryParentMixin, LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin,
                         HtmxFormMixin, UserFormKwargsMixin, GuardedFormMixin, CreateView):
    """Add an entry to a draft analysis (RG-BCM-01, RG-BCM-04)."""

    model = BiaEntry
    permission_required = "continuity.bia.update"
    form_class = BiaEntryCreateForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/entry_form_modal.html"
    modal_title_create = _l("New entry")
    modal_title_update = _l("Edit entry")
    page_form_nav = "continuity:analysis-list"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["analysis"] = self.analysis
        return kwargs

    def get_success_url(self):
        return f"{self.analysis.get_absolute_url()}#entries"


class _EntryMixin:
    model = BiaEntry
    page_form_nav = "continuity:analysis-list"

    def get_queryset(self):
        return scoped_queryset(self.request.user, BiaEntry.objects.select_related("analysis"))

    def get_form_parent(self):
        return self.object.analysis

    def get_success_url(self):
        return f"{self.object.analysis.get_absolute_url()}#entries"


class BiaEntryUpdateView(_EntryMixin, LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin,
                         HtmxFormMixin, UserFormKwargsMixin, GuardedFormMixin, UpdateView):
    permission_required = "continuity.bia.update"
    form_class = BiaEntryForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/entry_form_modal.html"
    modal_title_create = _l("New entry")
    modal_title_update = _l("Edit entry")


class BiaEntryImpactView(LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin, HtmxFormMixin, FormView):
    """RG-BCM-02 : the impact grid of an entry."""

    permission_required = "continuity.bia.update"
    form_class = BiaImpactForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/entry_form_modal.html"
    modal_title_create = _l("Impacts")
    page_form_nav = "continuity:analysis-list"

    @cached_property
    def entry(self):
        qs = BiaEntry.objects.select_related("analysis", "activity", "essential_asset")
        return get_scoped_object_or_404(self.request.user, qs, pk=self.kwargs["pk"])

    def get_form_parent(self):
        return self.entry.analysis

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["entry"] = self.entry
        return kwargs

    def form_valid(self, form):
        if getattr(form, "frozen_note", None):
            form.add_error(None, form.frozen_note)
            return self.form_invalid(form)
        entry = self.entry
        entry.impacts = form.impacts()
        try:
            entry.full_clean()
            entry.save()
        except (ValidationError, LifecycleProtectedError) as exc:
            form.add_error(None, exc.messages if isinstance(exc, ValidationError) else str(exc))
            return self.form_invalid(form)
        messages.success(self.request, _("The impacts of %(target)s were saved.") % {"target": entry.target})
        return _done(self.request, f"{entry.analysis.get_absolute_url()}#entries")


class BiaEntryDeleteView(_EntryMixin, LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin,
                         ProtectedDeleteMixin, DeleteView):
    permission_required = "continuity.bia.update"
    template_name = "continuity/confirm_delete_modal.html"


# ══ Continuity plans ════════════════════════════════════════

_RTO_NOT_MET = "rto_not_met"
_OVERDUE = "overdue"


class PlanListView(_FilteredListMixin, *_LIST_BASES, ListView):
    """The register of continuity plans (ISO 22301 clause 8.4)."""

    model = ContinuityPlan
    permission_required = "continuity.plan.read"
    context_object_name = "plans"
    template_name = "continuity/plan_list.html"
    table_body_template_name = "continuity/plan_table_body.html"
    sortable_fields = {
        "reference": "reference", "name": "name", "type": "plan_type", "owner": "owner__last_name",
        "status": "workflow_state", "next_exercise": "next_exercise_due",
    }
    default_sort = "reference"
    search_fields = ["reference", "name", "strategy"]
    text_filters = _TEXT_FILTERS
    columns = [
        {"key": "reference", "label": _l("Ref."), "always": True},
        {"key": "name", "label": _l("Name"), "always": True},
        {"key": "type", "label": _l("Type")},
        {"key": "owner", "label": _l("Owner")},
        {"key": "next_exercise", "label": _l("Next exercise due")},
        {"key": "status", "label": _l("Status")},
        {"key": "actions", "label": _l("Actions"), "always": True},
    ]

    @cached_property
    def filter_groups(self):
        owners = _users_with("owned_continuity_plans")
        return [
            {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": _state_options(PLAN_STATES)},
            {"param": "type", "field": "plan_type", "label": _l("Type"), "options": PlanType.choices},
            {"param": "owner", "field": "owner", "label": _l("Owner"), "options": [(str(u.pk), u.display_name) for u in owners]},
            {"param": "scope", "field": "scopes", "label": _l("Scope"), "options": _scope_options(self.request.user)},
        ]

    def get_queryset(self):
        qs = super().get_queryset().select_related("owner").prefetch_related("scopes")
        flag = self.request.GET.get("flag")
        if flag == _OVERDUE:
            qs = qs.filter(workflow_state=PLAN_ACTIVE, next_exercise_due__lt=timezone.localdate())
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        base = getattr(self, "_summary_base_qs", None)
        ctx["today"] = timezone.localdate()
        if base is not None:
            base = base.order_by()
            active = base.filter(workflow_state=PLAN_ACTIVE)
            list_url = reverse("continuity:plan-list")
            not_met = sum(1 for plan in active if plan.rto_not_met)
            ctx["list_kpis"] = [
                {"label": _("Active plans"), "value": active.count(), "icon": "life-preserver", "tone": "success",
                 "url": f"{list_url}?status={PLAN_ACTIVE}"},
                {"label": _("Exercise overdue"), "icon": "calendar-x", "tone": "danger",
                 "value": active.filter(next_exercise_due__lt=timezone.localdate()).count(),
                 "url": f"{list_url}?flag={_OVERDUE}"},
                {"label": _("Recovery time objective not met"), "value": not_met, "icon": "stopwatch", "tone": "warning"},
                {"label": _("Activated now"), "icon": "exclamation-octagon", "tone": "danger",
                 "value": PlanActivation.objects.filter(plan__in=base.values("pk"), workflow_state=ACTIVATION_ACTIVE).count(),
                 "url": f"{reverse('continuity:activation-list')}?status={ACTIVATION_ACTIVE}"},
            ]
        return ctx


class PlanDetailView(*_DETAIL_BASES, DetailView):
    model = ContinuityPlan
    permission_required = "continuity.plan.read"
    template_name = "continuity/plan_detail.html"
    context_object_name = "plan"
    edit_url_name = "continuity:plan-update"
    edit_permission = "continuity.plan.update"

    def get_queryset(self):
        return super().get_queryset().select_related("owner", "approved_by", "document").prefetch_related(
            "scopes", "tags",
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        plan = self.object
        user = self.request.user
        ctx.update({
            "steps": list(plan.steps.select_related("owner_role").order_by("order", "created_at")),
            "activities": list(scoped_queryset(user, plan.activities.all()).order_by("reference")),
            "essential_assets": list(scoped_queryset(user, plan.essential_assets.all()).order_by("reference")),
            "support_assets": list(scoped_queryset(user, plan.support_assets.all()).order_by("reference")),
            "sites": list(scoped_queryset(user, plan.sites.all()).order_by("reference")),
            "requirements": list(
                scoped_queryset(user, plan.requirements.all()).select_related("framework")
                .order_by("framework__name", "requirement_number")
            ),
            "exercises": list(plan.exercises.select_related("facilitator").order_by("-scheduled_on")),
            "activations": list(plan.activations.select_related("incident", "activated_by").order_by("-activated_at")),
            "feasibility": plan.feasibility(),
            "active_activation": plan.active_activation,
            "is_draft": plan.workflow_state == PLAN_DRAFT,
            "is_active": plan.workflow_state == PLAN_ACTIVE,
        })
        if plan.workflow_state != PLAN_DRAFT:
            _frozen_context(ctx)
        return ctx


class PlanCreateView(LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin, HtmxFormMixin,
                     UserFormKwargsMixin, CreatedByMixin, CreateView):
    model = ContinuityPlan
    permission_required = "continuity.plan.create"
    form_class = PlanCreateForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/plan_form_modal.html"
    modal_title_create = _l("New continuity plan")
    modal_title_update = _l("Edit continuity plan")
    land_on_record = True

    def get_success_url(self):
        return self.object.get_absolute_url()


class PlanUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, PageFormNavMixin,
                     HtmxFormMixin, UserFormKwargsMixin, GuardedFormMixin, UpdateView):
    model = ContinuityPlan
    permission_required = "continuity.plan.update"
    form_class = PlanForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/plan_form_modal.html"
    modal_title_create = _l("New continuity plan")
    modal_title_update = _l("Edit continuity plan")
    land_on_record = True

    def get_success_url(self):
        return self.object.get_absolute_url()


class PlanDeleteView(LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin, ScopeFilterMixin,
                     ProtectedDeleteMixin, DeleteView):
    """Only a draft plan never exercised is deletable; otherwise it is retired."""

    model = ContinuityPlan
    permission_required = "continuity.plan.delete"
    template_name = "continuity/confirm_delete_modal.html"

    def get_success_url(self):
        return reverse("continuity:plan-list")

    def get_refused_url(self):
        return self.object.get_absolute_url()


# ── Recovery steps ──────────────────────────────────────────


class RecoveryStepCreateView(LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin, HtmxFormMixin,
                             UserFormKwargsMixin, GuardedFormMixin, CreateView):
    model = RecoveryStep
    permission_required = "continuity.plan.update"
    form_class = RecoveryStepForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/step_form_modal.html"
    modal_title_create = _l("New recovery step")
    modal_title_update = _l("Edit recovery step")

    @cached_property
    def plan(self):
        return get_scoped_object_or_404(self.request.user, ContinuityPlan, pk=self.kwargs["plan_pk"])

    def get_form_parent(self):
        return self.plan

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["plan"] = self.plan
        return kwargs

    def get_success_url(self):
        return f"{self.plan.get_absolute_url()}#steps"


class _StepMixin:
    model = RecoveryStep

    def get_queryset(self):
        return scoped_queryset(self.request.user, RecoveryStep.objects.select_related("plan"))

    def get_form_parent(self):
        return self.object.plan

    def get_success_url(self):
        return f"{self.object.plan.get_absolute_url()}#steps"


class RecoveryStepUpdateView(_StepMixin, LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin,
                             HtmxFormMixin, UserFormKwargsMixin, GuardedFormMixin, UpdateView):
    permission_required = "continuity.plan.update"
    form_class = RecoveryStepForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/step_form_modal.html"
    modal_title_create = _l("New recovery step")
    modal_title_update = _l("Edit recovery step")


class RecoveryStepDeleteView(_StepMixin, LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin,
                             ProtectedDeleteMixin, DeleteView):
    permission_required = "continuity.plan.update"
    template_name = "continuity/confirm_delete_modal.html"


class RecoveryStepMoveView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """*Move up* / *Move down* while the plan is a draft (no dragging)."""

    permission_required = "continuity.plan.update"

    def post(self, request, pk, direction):
        step = get_scoped_object_or_404(request.user, RecoveryStep.objects.select_related("plan"), pk=pk)
        try:
            move_step(step, -1 if direction == "up" else 1)
        except LifecycleProtectedError as exc:
            messages.error(request, str(exc))
        return _done(request, f"{step.plan.get_absolute_url()}#steps")


# ── Activation ──────────────────────────────────────────────


class ActivatePlanView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, UserFormKwargsMixin, FormView):
    """RG-BCM-16 : activate a plan, from its page (``?plan=``) or from an
    incident (``?incident=``)."""

    permission_required = "continuity.activation.create"
    form_class = ActivationForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/activation_form_modal.html"
    modal_title_create = _l("Activate a plan")

    def _named(self, model, key):
        raw = self.request.GET.get(key) or self.request.POST.get(f"_{key}")
        if not raw:
            return None
        try:
            return get_scoped_object_or_404(self.request.user, model, pk=raw)
        except (ValueError, ValidationError):
            return None

    @cached_property
    def plan(self):
        return self._named(ContinuityPlan, "plan")

    @cached_property
    def incident(self):
        from incidents.models import Incident

        return self._named(Incident, "incident")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs.update(plan=self.plan, incident=self.incident)
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if not ctx.get("is_modal"):
            ctx["cancel_url"] = (self.plan or self.incident).get_absolute_url() if (self.plan or self.incident) else reverse("continuity:activation-list")
            ctx["form_nav"] = "continuity:activation-list"
            ctx["form_accent"] = "continuity"
        return ctx

    def form_valid(self, form):
        try:
            activation = activate_plan(
                form.cleaned_data["plan"], self.request.user, form.cleaned_data["reason"],
                incident=form.cleaned_data.get("incident"),
            )
        except DomainRefusalError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, _("Plan %(plan)s activated : %(ref)s.") % {
            "plan": activation.plan.reference, "ref": activation.reference,
        })
        return _done(self.request, activation.get_absolute_url())


# ══ Exercises ══════════════════════════════════════════════


class ExerciseListView(_FilteredListMixin, *_LIST_BASES, ListView):
    """Every exercise, planned or conducted, with its outcome."""

    model = ContinuityExercise
    permission_required = "continuity.exercise.read"
    context_object_name = "exercises"
    template_name = "continuity/exercise_list.html"
    table_body_template_name = "continuity/exercise_table_body.html"
    sortable_fields = {
        "reference": "reference", "name": "name", "plan": "plan__reference", "type": "exercise_type",
        "scheduled_on": "scheduled_on", "outcome": "outcome", "status": "workflow_state",
    }
    default_sort = "scheduled_on"
    default_sort_order = "desc"
    search_fields = ["reference", "name", "plan__reference", "plan__name"]
    text_filters = _TEXT_FILTERS
    columns = [
        {"key": "reference", "label": _l("Ref."), "always": True},
        {"key": "name", "label": _l("Name"), "always": True},
        {"key": "plan", "label": _l("Continuity plan")},
        {"key": "type", "label": _l("Type")},
        {"key": "scheduled_on", "label": _l("Scheduled on")},
        {"key": "outcome", "label": _l("Outcome")},
        {"key": "status", "label": _l("Status")},
        {"key": "actions", "label": _l("Actions"), "always": True},
    ]

    @cached_property
    def filter_groups(self):
        return [
            {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": _state_options(EXERCISE_STATES)},
            {"param": "type", "field": "exercise_type", "label": _l("Type"), "options": ExerciseType.choices},
            {"param": "outcome", "field": "outcome", "label": _l("Outcome"), "options": ExerciseOutcome.choices},
            {"param": "scope", "field": "plan__scopes", "label": _l("Scope"), "options": _scope_options(self.request.user)},
        ]

    def get_queryset(self):
        return super().get_queryset().select_related("plan", "facilitator")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        base = getattr(self, "_summary_base_qs", None)
        if base is not None:
            base = base.order_by()
            list_url = reverse("continuity:exercise-list")
            ctx["list_kpis"] = [
                {"label": _("Planned exercises"), "value": base.filter(workflow_state=EXERCISE_PLANNED).count(),
                 "icon": "calendar-event", "tone": "info", "url": f"{list_url}?status={EXERCISE_PLANNED}"},
                {"label": _("Validated exercises"), "value": reportable(base).count(), "icon": "patch-check",
                 "tone": "success"},
                {"label": _("Partial or failed"), "icon": "x-circle", "tone": "danger",
                 "value": reportable(base).filter(outcome__in=[ExerciseOutcome.PARTIAL, ExerciseOutcome.FAIL]).count()},
            ]
        return ctx


class ExerciseDetailView(*_DETAIL_BASES, DetailView):
    model = ContinuityExercise
    permission_required = "continuity.exercise.read"
    template_name = "continuity/exercise_detail.html"
    context_object_name = "exercise"
    edit_url_name = "continuity:exercise-update"
    edit_permission = "continuity.exercise.update"

    def get_queryset(self):
        return super().get_queryset().select_related("plan", "facilitator", "validated_by").prefetch_related(
            "participants", "tags",
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        exercise = self.object
        ctx.update({
            "plan": exercise.plan,
            "findings": list(scoped_queryset(self.request.user, exercise.findings.all()).order_by("created_at")),
            "needs_finding": exercise.needs_finding,
            "objective_met": exercise.objective_met,
            "smallest_rto_hours": exercise.plan.smallest_covered_rto_hours,
            "is_planned": exercise.workflow_state == EXERCISE_PLANNED,
        })
        if exercise.workflow_state != EXERCISE_PLANNED:
            _frozen_context(ctx)
        return ctx


class ExerciseCreateView(LoginRequiredMixin, PermissionRequiredMixin, PageFormNavMixin, HtmxFormMixin,
                         UserFormKwargsMixin, CreatedByMixin, GuardedFormMixin, CreateView):
    """Plan an exercise of an active plan (``?plan=`` preselects it)."""

    model = ContinuityExercise
    permission_required = "continuity.exercise.create"
    form_class = ExerciseCreateForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/exercise_form_modal.html"
    modal_title_create = _l("New exercise")
    modal_title_update = _l("Edit exercise")
    page_form_nav = "continuity:exercise-list"
    land_on_record = True

    @cached_property
    def plan(self):
        raw = self.request.GET.get("plan")
        if not raw:
            return None
        try:
            return get_scoped_object_or_404(self.request.user, ContinuityPlan, pk=raw)
        except (ValueError, ValidationError):
            return None

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["plan"] = self.plan
        return kwargs

    def get_success_url(self):
        return self.object.get_absolute_url()


class ExerciseUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, PageFormNavMixin,
                         HtmxFormMixin, UserFormKwargsMixin, GuardedFormMixin, UpdateView):
    model = ContinuityExercise
    permission_required = "continuity.exercise.update"
    form_class = ExerciseForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/exercise_form_modal.html"
    modal_title_create = _l("New exercise")
    modal_title_update = _l("Edit exercise")
    page_form_nav = "continuity:exercise-list"
    land_on_record = True

    def get_form_parent(self):
        return self.object.plan

    def get_success_url(self):
        return self.object.get_absolute_url()


class ExerciseDeleteView(LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin, ScopeFilterMixin,
                         ProtectedDeleteMixin, DeleteView):
    model = ContinuityExercise
    permission_required = "continuity.exercise.delete"
    template_name = "continuity/confirm_delete_modal.html"

    def get_success_url(self):
        return self.object.plan.get_absolute_url()

    def get_refused_url(self):
        return self.object.get_absolute_url()


class RaiseFindingView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, FormView):
    """RG-BCM-15 : raise a finding from a validated partial or failed exercise, once."""

    permission_required = "continuity.exercise.approve"
    form_class = RaiseFindingForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/raise_finding_form_modal.html"
    modal_title_create = _l("Raise a finding")

    @cached_property
    def exercise(self):
        qs = ContinuityExercise.objects.select_related("plan")
        return get_scoped_object_or_404(self.request.user, qs, pk=self.kwargs["pk"])

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.has_perm(self.permission_required):
            if not self.exercise.needs_finding:
                messages.error(request, _("A finding is raised once, from a validated partial or failed exercise."))
                return _done(request, self.exercise.get_absolute_url())
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["exercise"] = self.exercise
        if not ctx.get("is_modal"):
            ctx["cancel_url"] = self.exercise.get_absolute_url()
            ctx["form_nav"] = "continuity:exercise-list"
            ctx["form_accent"] = "continuity"
        return ctx

    def form_valid(self, form):
        try:
            finding = self.exercise.raise_finding(
                self.request.user, form.cleaned_data["finding_type"], form.cleaned_data.get("recommendation", ""),
            )
        except (DomainRefusalError, ValidationError) as exc:
            form.add_error(None, exc.messages if isinstance(exc, ValidationError) else str(exc))
            return self.form_invalid(form)
        messages.success(self.request, _("Finding %(ref)s was raised from exercise %(exercise)s.") % {
            "ref": finding.reference, "exercise": self.exercise.reference,
        })
        return _done(self.request, reverse("compliance:finding-detail", args=[finding.pk]))


# ══ Activations ═════════════════════════════════════════════


class ActivationListView(_FilteredListMixin, *_LIST_BASES, ListView):
    """Every activation of a plan, the active ones first."""

    model = PlanActivation
    permission_required = "continuity.activation.read"
    context_object_name = "activations"
    template_name = "continuity/activation_list.html"
    table_body_template_name = "continuity/activation_table_body.html"
    sortable_fields = {
        "reference": "reference", "plan": "plan__reference", "activated_at": "activated_at",
        "stood_down_at": "stood_down_at", "status": "workflow_state",
    }
    default_sort = "activated_at"
    default_sort_order = "desc"
    search_fields = ["reference", "plan__reference", "plan__name", "reason"]
    text_filters = [{"param": "reference", "field": "reference", "label": _l("Reference")}]
    columns = [
        {"key": "reference", "label": _l("Ref."), "always": True},
        {"key": "plan", "label": _l("Continuity plan"), "always": True},
        {"key": "incident", "label": _l("Incident")},
        {"key": "activated_at", "label": _l("Activated at")},
        {"key": "stood_down_at", "label": _l("Stood down at")},
        {"key": "status", "label": _l("Status")},
    ]

    @cached_property
    def filter_groups(self):
        return [
            {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": _state_options(ACTIVATION_STATES)[1:]},
            {"param": "scope", "field": "plan__scopes", "label": _l("Scope"), "options": _scope_options(self.request.user)},
        ]

    def get_queryset(self):
        return super().get_queryset().select_related("plan", "incident", "activated_by")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        base = getattr(self, "_summary_base_qs", None)
        if base is not None:
            base = base.order_by()
            list_url = reverse("continuity:activation-list")
            ctx["list_kpis"] = [
                {"label": _("Active activations"), "icon": "exclamation-octagon", "tone": "danger",
                 "value": base.filter(workflow_state=ACTIVATION_ACTIVE).count(),
                 "url": f"{list_url}?status={ACTIVATION_ACTIVE}"},
                {"label": _("Activations this year"), "icon": "calendar3", "tone": "info",
                 "value": base.filter(activated_at__year=timezone.localdate().year).count()},
            ]
        return ctx


class ActivationDetailView(*_DETAIL_BASES, DetailView):
    model = PlanActivation
    permission_required = "continuity.activation.read"
    template_name = "continuity/activation_detail.html"
    context_object_name = "activation"

    def get_queryset(self):
        return super().get_queryset().select_related(
            "plan", "incident", "activated_by", "stood_down_by",
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        activation = self.object
        reached = {
            entry.step_id: entry for entry in activation.log_entries.filter(kind=LogEntryKind.STEP_REACHED)
        }
        steps = list(activation.plan.steps.select_related("owner_role").order_by("order"))
        for step in steps:
            step.reached_entry = reached.get(step.pk)
        ctx.update({
            "plan": activation.plan,
            "log": list(activation.log_entries.select_related("author", "step").order_by("-logged_at", "-id")),
            "steps": steps,
            "is_active": activation.workflow_state == ACTIVATION_ACTIVE,
            "log_form": restrict_form_relations(LogEntryForm(activation=activation), self.request.user)
            if activation.workflow_state == ACTIVATION_ACTIVE else None,
        })
        return ctx


class LogEntryCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, FormView):
    """RG-BCM-17 : append a line to the log of an active activation."""

    permission_required = "continuity.activation.update"
    form_class = LogEntryForm
    template_name = "continuity/form_page.html"
    modal_template_name = "continuity/log_form_modal.html"
    modal_title_create = _l("Add to the log")

    @cached_property
    def activation(self):
        qs = PlanActivation.objects.select_related("plan")
        return get_scoped_object_or_404(self.request.user, qs, pk=self.kwargs["pk"])

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["activation"] = self.activation
        step = self.request.GET.get("step")
        if step and self.request.method == "GET":
            kwargs["initial"] = {**kwargs.get("initial", {}), "step": step}
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if not ctx.get("is_modal"):
            ctx["cancel_url"] = self.activation.get_absolute_url()
            ctx["form_nav"] = "continuity:activation-list"
            ctx["form_accent"] = "continuity"
        return ctx

    def form_valid(self, form):
        try:
            add_log_entry(self.activation, self.request.user, form.cleaned_data.get("text"), form.cleaned_data.get("step"))
        except DomainRefusalError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        return _done(self.request, f"{self.activation.get_absolute_url()}#log")
