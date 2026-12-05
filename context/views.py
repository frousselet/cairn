# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import json
import math

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import formats
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from accounts.mixins import HistoryUrlMixin, LifecycleStepperMixin, ScopeFilterMixin
from accounts.views import PermissionRequiredMixin
from controls.integrations import linked_controls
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
from core.query_params import parse_uuid
from .constants import (
    ActivityStatus,
    CollectionMethod,
    FeedbackChannel,
    FeedbackSeverity,
    FeedbackStatus,
    Criticality,
    ImpactLevel,
    IndicatorStatus,
    IndicatorType,
    IssueStatus,
    IssueType,
    ObjectiveCategory,
    ObjectiveStatus,
    PREDEFINED_SOURCE_FORMAT,
    RoleStatus,
    RoleType,
    StakeholderStatus,
)
from .forms import (
    ActivityCreateForm,
    ActivityUpdateForm,
    IndicatorCreateForm,
    IndicatorUpdateForm,
    IndicatorMeasurementForm,
    PredefinedIndicatorCreateForm,
    PredefinedIndicatorUpdateForm,
    IssueCreateForm,
    IssueUpdateForm,
    ObjectiveCreateForm,
    ObjectiveUpdateForm,
    ResponsibilityForm,
    RoleCreateForm,
    RoleUpdateForm,
    ScopeCreateForm,
    ScopeUpdateForm,
    StakeholderCreateForm,
    StakeholderExpectationForm,
    StakeholderFeedbackCreateForm,
    StakeholderFeedbackUpdateForm,
    StakeholderUpdateForm,
    SwotAnalysisCreateForm,
    SwotAnalysisUpdateForm,
    SwotItemForm,
    SwotStrategyForm,
)
from .models import (
    Activity,
    Indicator,
    IndicatorMeasurement,
    Issue,
    Objective,
    Responsibility,
    Role,
    Scope,
    Stakeholder,
    StakeholderExpectation,
    StakeholderFeedback,
    SwotAnalysis,
    SwotItem,
    SwotStrategy,
    Tag,
)
from core.scoping import get_scoped_object_or_404, get_scoped_object_or_none, scoped_queryset


# ── Mixins ──────────────────────────────────────────────────

class CreatedByMixin:
    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)




# ── Dashboard indicator helpers ──────────────────────────────

DASHBOARD_INDICATOR_SLOTS = 10


def _format_number(value):
    """Format a numeric string with locale-aware thousand separators."""
    try:
        num = float(value)
    except (ValueError, TypeError):
        return value
    # A stored "nan" / "inf" parses as a float but int(num) below raises
    # ValueError / OverflowError, crashing every dashboard render. Display the
    # raw value instead of formatting a non-finite number.
    if not math.isfinite(num):
        return value
    # For string values with an explicit decimal point, preserve original precision
    if isinstance(value, str) and '.' in value:
        decimal_pos = len(value.strip().split('.')[-1])
        return formats.number_format(num, decimal_pos=decimal_pos, use_l10n=True)
    # Use integer display when there is no fractional part
    if num == int(num):
        return formats.number_format(int(num), use_l10n=True)
    return formats.number_format(num, decimal_pos=1, use_l10n=True)


def build_indicator_slot(ind, show_chart):
    """Build a single indicator's dashboard slot (value, trend, sparkline).

    ``ind`` is an :class:`Indicator` (ideally with ``measurements`` prefetched).
    Returns the dict the KPI-card template consumes. Shared by the legacy pinned
    KPI strip and the per-indicator dashboard widget.
    """
    # Fetch enough measurements for sparklines when the chart is enabled.
    limit = 20 if show_chart else 2
    if "measurements" in getattr(ind, "_prefetched_objects_cache", {}):
        # The caller prefetched them (the dashboard does, for every indicator
        # at once) : ordering and slicing in the database here would discard
        # that and issue one query per indicator.
        measurements = sorted(
            ind.measurements.all(), key=lambda m: m.recorded_at, reverse=True
        )[:limit]
    else:
        measurements = list(ind.measurements.order_by("-recorded_at")[:limit])
    current = measurements[0] if measurements else None
    previous = measurements[1] if len(measurements) > 1 else None

    trend = None
    trend_value = None
    delta_display = ""
    if current and previous and ind.format == "number":
        try:
            cur_val = float(current.value)
            prev_val = float(previous.value)
            diff = cur_val - prev_val
            trend_value = diff
            if diff > 0:
                trend = "up"
                delta_display = "+" + _format_number(diff)
            elif diff < 0:
                trend = "down"
                delta_display = _format_number(diff)
            else:
                trend = "stable"
        except (ValueError, TypeError):
            pass
    elif current and previous and ind.format == "boolean":
        cur_bool = current.value.lower() in ("true", "1", "yes")
        prev_bool = previous.value.lower() in ("true", "1", "yes")
        trend = "changed" if cur_bool != prev_bool else "stable"

    # Formatted current value with thousand separators.
    formatted_value = None
    if ind.format == "number" and ind.current_value:
        formatted_value = _format_number(ind.current_value)

    # Build sparkline values (chronological, numeric only).
    sparkline_data = []
    if show_chart and ind.format == "number" and len(measurements) >= 2:
        for m in reversed(measurements):
            try:
                sparkline_data.append(float(m.value))
            except (ValueError, TypeError):
                continue

    return {
        "indicator": ind,
        "current_measurement": current,
        "previous_measurement": previous,
        "trend": trend,
        "trend_value": trend_value,
        "delta_display": delta_display,
        "formatted_value": formatted_value,
        "show_chart": show_chart,
        "sparkline_data": sparkline_data,
    }


def get_dashboard_indicator_slots(user):
    """Load pinned indicators with trend + sparkline data, padded to 10 slots."""
    pinned_ids = user.dashboard_indicators or []
    chart_ids = {str(i) for i in (user.dashboard_indicator_charts or [])}

    indicator_map = {}
    if pinned_ids:
        # Among the indicators the user may reach : a pinned indicator since
        # moved out of reach leaves its slot empty.
        indicators = scoped_queryset(user, Indicator.objects.filter(
            id__in=pinned_ids,
        )).prefetch_related("measurements")
        for ind in indicators:
            indicator_map[str(ind.pk)] = build_indicator_slot(ind, str(ind.pk) in chart_ids)

    # Build ordered list, padded with None for empty slots
    slots = []
    for pid in pinned_ids:
        if pid in indicator_map:
            slots.append(indicator_map[pid])
    while len(slots) < DASHBOARD_INDICATOR_SLOTS:
        slots.append(None)
    return slots


# ── Scope ───────────────────────────────────────────────────

# Workflow-state facet options mirroring the old status chips (draft / validated
# / archived); the lifecycle's "pending" state was never offered as a chip.
WORKFLOW_STATUS_OPTIONS = [
    ("draft", _l("Draft")),
    ("validated", _l("Validated")),
    ("archived", _l("Archived")),
]

# Scopes run the standardised perimeter lifecycle (core/lifecycle.py), so their
# status facet offers the lifecycle step codes, not the default-workflow ones.
SCOPE_STATUS_OPTIONS = [
    ("draft", _l("Draft")),
    ("definition", _l("Definition")),
    ("validation", _l("Validation")),
    ("in_force", _l("In force")),
    ("archived", _l("Archived")),
]

SCOPE_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": SCOPE_STATUS_OPTIONS},
]
SCOPE_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Name")},
]
SCOPE_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "status", "label": _l("Status")},
    {"key": "effective_date", "label": _l("Effective date")},
    {"key": "responsible", "label": _l("Responsible")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class ScopeListView(LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Scope
    permission_required = "context.scope.read"
    template_name = "context/scope_list.html"
    context_object_name = "scopes"
    filter_groups = SCOPE_FILTER_GROUPS
    text_filters = SCOPE_TEXT_FILTERS
    columns = SCOPE_COLUMNS
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "version": "version",
        "workflow_state": "workflow_state",
        "effective_date": "effective_date",
        "review_date": "review_date",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]
    paginate_by = None  # tree view shows all

    def get_queryset(self):
        qs = super().get_queryset().select_related("parent_scope")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["scopes"] = self._build_tree(list(ctx["scopes"]))
        return ctx

    @staticmethod
    def _build_tree(scopes):
        """Return scopes in depth-first tree order, annotated with tree_level/tree_indent.

        Sibling order is preserved from the queryset (i.e. server-side sort
        applies within each parent group, keeping the hierarchy intact).
        """
        by_parent = {}
        for s in scopes:
            by_parent.setdefault(s.parent_scope_id, []).append(s)

        result = []
        visited = set()

        def walk(parent_id, level):
            for s in by_parent.get(parent_id, []):
                s.tree_level = level
                s.tree_indent = level * 24
                result.append(s)
                visited.add(s.pk)
                walk(s.pk, level + 1)

        walk(None, 0)

        # Orphans (parent filtered out by scope access)
        for s in scopes:
            if s.pk not in visited:
                s.tree_level = 0
                s.tree_indent = 0
                result.append(s)

        return result


class ScopeDetailView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, LifecycleStepperMixin, HistoryUrlMixin, CompleteOnRecordMixin, DetailView):
    model = Scope
    permission_required = "context.scope.read"
    template_name = "context/scope_detail.html"
    context_object_name = "scope"
    # The scope is completed on this page, one card at a time.
    edit_url_name = "context:scope-update"
    edit_permission = "context.scope.update"

    def get_queryset(self):
        return super().get_queryset().select_related("parent_scope")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ancestors = self.object.get_ancestors()
        ctx["ancestors"] = ancestors
        # Scope ancestry for the page_header breadcrumb (Scopes > parent ref >
        # ... > current ref): references linking to each ancestor's detail page.
        ctx["scope_breadcrumb"] = [
            {"label": a.reference, "url": reverse("context:scope-detail", kwargs={"pk": a.pk})}
            for a in ancestors
        ]
        ctx["children"] = self.object.children.exclude(workflow_state="archived")
        # Strategic KPI tiles for the detail rail : the perimeter's compliance
        # posture, security objectives and the value it protects. Counts use the
        # governance-reportable set so the rail mirrors what counts in reports.
        from compliance.services import (
            active_frameworks_for_scoring,
            overall_compliance_rate,
        )
        from core.lifecycle import reportable

        scope = self.object
        scoped_frameworks = scope.frameworks.all()
        ctx["kpi_compliance_rate"] = (
            overall_compliance_rate(scoped_frameworks)
            if active_frameworks_for_scoring(scoped_frameworks).exists()
            else None
        )
        ctx["kpi_objectives"] = reportable(scope.objective_set.all()).count()
        ctx["kpi_essential_assets"] = reportable(scope.essentialasset_set.all()).count()
        # Hero map payload : the perimeter's own included sites PLUS the sites of
        # all its sub-scopes (descendants), deduplicated and geocoded client-side
        # from their address (like the supplier address map). A parent perimeter's
        # map therefore shows the geographic footprint of its whole subtree. The
        # "Included sites" badges above stay the scope's own direct sites.
        included = scope.included_sites.all()
        ctx["included_sites"] = included
        footprint = {}
        for source in [scope, *scope.get_descendants()]:
            for site in source.included_sites.all():
                if site.pk not in footprint and (site.address or "").strip():
                    footprint[site.pk] = site
        map_sites = [
            {"name": site.full_path, "address": (site.address or "").strip()}
            for site in footprint.values()
        ]
        ctx["scope_sites_json"] = json.dumps(map_sites)
        ctx["has_site_map"] = bool(map_sites)
        return ctx


class ScopeCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Scope
    permission_required = "context.scope.create"
    form_class = ScopeCreateForm
    template_name = "context/scope_form.html"
    modal_template_name = "context/scope_form_modal.html"
    modal_title_create = _l("New scope")
    modal_title_update = _l("Edit scope")
    success_url = reverse_lazy("context:scope-list")
    # Created with its name and what it covers, then completed on its page.
    land_on_record = True

    def get_initial(self):
        """A sub-scope is started from its parent : ``?parent=<pk>``."""
        initial = super().get_initial()
        parent = get_scoped_object_or_none(self.request.user, Scope, pk=parse_uuid(self.request.GET.get("parent")))
        if parent is not None:
            initial["parent_scope"] = parent.pk
        return initial

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ScopeUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, UpdateView):
    model = Scope
    permission_required = "context.scope.update"
    form_class = ScopeUpdateForm
    template_name = "context/scope_form.html"
    modal_template_name = "context/scope_form_modal.html"
    modal_title_create = _l("New scope")
    modal_title_update = _l("Edit scope")
    success_url = reverse_lazy("context:scope-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ScopeDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Scope
    permission_required = "context.scope.delete"
    template_name = "context/confirm_delete.html"
    success_url = reverse_lazy("context:scope-list")


# ── Issue ───────────────────────────────────────────────────

ISSUE_FILTER_GROUPS = [
    {"param": "type", "field": "type", "label": _l("Type"), "options": IssueType.choices},
    {"param": "impact", "field": "impact_level", "label": _l("Impact"), "options": ImpactLevel.choices},
    {"param": "status", "field": "status", "label": _l("Status"), "options": IssueStatus.choices},
]
ISSUE_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Title")},
]
ISSUE_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Title"), "always": True},
    {"key": "scopes", "label": _l("Scopes")},
    {"key": "category", "label": _l("Category")},
    {"key": "impact", "label": _l("Impact")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class IssueListView(LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Issue
    permission_required = "context.issue.read"
    template_name = "context/issue_list.html"
    context_object_name = "issues"
    status_field = "status"
    filter_groups = ISSUE_FILTER_GROUPS
    text_filters = ISSUE_TEXT_FILTERS
    columns = ISSUE_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "type": "type",
        "category": "category",
        "impact": "impact_level",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Entity-specific KPI tiles for the rail, over the scope-filtered list
        # (the summary base captured before the facets are applied).
        base = getattr(self, "_summary_base_qs", None)
        if base is not None:
            ctx["list_kpis"] = [
                {"label": _("Total issues"), "value": base.count(), "icon": "exclamation-triangle", "tone": "accent"},
                {"label": _("Critical impact"), "value": base.filter(impact_level=ImpactLevel.CRITICAL).count(), "icon": "fire", "tone": "danger"},
                {"label": _("Active"), "value": base.filter(status=IssueStatus.ACTIVE).count(), "icon": "activity", "tone": "warning"},
                {"label": _("Closed"), "value": base.filter(status=IssueStatus.CLOSED).count(), "icon": "check-circle", "tone": "success"},
            ]
        return ctx


class IssueDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "context:issue-update"
    edit_permission = "context.issue.update"
    model = Issue
    permission_required = "context.issue.read"
    template_name = "context/issue_detail.html"
    context_object_name = "issue"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        # What it is linked to, within the reader's scopes.
        ctx["related_stakeholders"] = scoped_queryset(user, self.object.related_stakeholders.all())
        ctx["answering_objectives"] = scoped_queryset(user, self.object.related_objectives.all())
        ctx["can_create_objective"] = user.has_perm("context.objective.create")
        return ctx


class IssueCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Issue
    permission_required = "context.issue.create"
    form_class = IssueCreateForm
    template_name = "context/issue_form.html"
    modal_template_name = "context/issue_form_modal.html"
    modal_title_create = _l("New issue")
    modal_title_update = _l("Edit issue")
    success_url = reverse_lazy("context:issue-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class IssueUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = Issue
    permission_required = "context.issue.update"
    form_class = IssueUpdateForm
    template_name = "context/issue_form.html"
    modal_template_name = "context/issue_form_modal.html"
    modal_title_create = _l("New issue")
    modal_title_update = _l("Edit issue")
    success_url = reverse_lazy("context:issue-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class IssueDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Issue
    permission_required = "context.issue.delete"
    template_name = "context/confirm_delete.html"
    success_url = reverse_lazy("context:issue-list")


# ── Stakeholder ─────────────────────────────────────────────

STAKEHOLDER_FILTER_GROUPS = [
    {"param": "type", "field": "type", "label": _l("Type"), "options": IssueType.choices},
    {"param": "status", "field": "status", "label": _l("Status"), "options": StakeholderStatus.choices},
]
STAKEHOLDER_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Name")},
]
STAKEHOLDER_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "scopes", "label": _l("Scopes")},
    {"key": "category", "label": _l("Category")},
    {"key": "influence", "label": _l("Influence")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class StakeholderListView(LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Stakeholder
    permission_required = "context.stakeholder.read"
    template_name = "context/stakeholder_list.html"
    context_object_name = "stakeholders"
    status_field = "status"
    filter_groups = STAKEHOLDER_FILTER_GROUPS
    text_filters = STAKEHOLDER_TEXT_FILTERS
    columns = STAKEHOLDER_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "type": "type",
        "category": "category",
        "influence": "influence_level",
        "interest": "interest_level",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class StakeholderDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "context:stakeholder-update"
    edit_permission = "context.stakeholder.update"
    model = Stakeholder
    permission_required = "context.stakeholder.read"
    template_name = "context/stakeholder_detail.html"
    context_object_name = "stakeholder"

    def get_queryset(self):
        return super().get_queryset().prefetch_related("expectations")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        # What it is linked to, within the reader's scopes.
        ctx["related_issues"] = scoped_queryset(user, self.object.related_issues.all())
        ctx["related_objectives"] = scoped_queryset(user, self.object.related_objectives.all())
        # What it told you : its feedback, within the reader's scopes.
        if user.has_perm("context.stakeholder_feedback.read"):
            ctx["feedback_items"] = scoped_queryset(
                user, self.object.feedback_items.order_by("-received_date", "-created_at"),
            )
        return ctx


class StakeholderCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Stakeholder
    permission_required = "context.stakeholder.create"
    form_class = StakeholderCreateForm
    template_name = "context/stakeholder_form.html"
    modal_template_name = "context/stakeholder_form_modal.html"
    modal_title_create = _l("New stakeholder")
    modal_title_update = _l("Edit stakeholder")
    success_url = reverse_lazy("context:stakeholder-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class StakeholderUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = Stakeholder
    permission_required = "context.stakeholder.update"
    form_class = StakeholderUpdateForm
    template_name = "context/stakeholder_form.html"
    modal_template_name = "context/stakeholder_form_modal.html"
    modal_title_create = _l("New stakeholder")
    modal_title_update = _l("Edit stakeholder")
    success_url = reverse_lazy("context:stakeholder-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class StakeholderDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Stakeholder
    permission_required = "context.stakeholder.delete"
    template_name = "context/confirm_delete.html"
    success_url = reverse_lazy("context:stakeholder-list")


# ── What a stakeholder expects ─────────────────────────────

class _ExpectationOfAStakeholder:
    """An expectation is a row of its stakeholder : its dialogs come from that page and go back to it."""

    model = StakeholderExpectation
    form_class = StakeholderExpectationForm
    template_name = "context/expectation_form.html"
    modal_template_name = "context/expectation_form_modal.html"
    modal_title_create = _l("New expectation")
    modal_title_update = _l("Edit expectation")

    def get_stakeholder(self):
        return self.object.stakeholder

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if not ctx.get("is_modal"):
            # The full-page fallback : Cancel and the breadcrumb lead to the stakeholder.
            stakeholder = self.get_stakeholder()
            ctx["cancel_url"] = self.get_success_url()
            ctx["form_nav"] = "context:stakeholder-list"
            ctx["form_parent_label"] = stakeholder.name
            ctx["form_parent_url"] = ctx["cancel_url"]
        return ctx

    def get_success_url(self):
        return reverse("context:stakeholder-detail", kwargs={"pk": self.get_stakeholder().pk})


class StakeholderExpectationCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, _ExpectationOfAStakeholder, HtmxFormMixin, CreateView
):
    permission_required = "context.expectation.create"

    def dispatch(self, request, *args, **kwargs):
        # The stakeholder it is added to is one the user may reach.
        self.stakeholder = get_scoped_object_or_404(request.user, Stakeholder, pk=kwargs["stakeholder_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_stakeholder(self):
        return self.stakeholder

    def form_valid(self, form):
        form.instance.stakeholder = self.stakeholder
        return super().form_valid(form)


class StakeholderExpectationUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, _ExpectationOfAStakeholder, HtmxFormMixin, UpdateView
):
    permission_required = "context.expectation.update"


class StakeholderExpectationDeleteView(LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin, DeleteView):
    model = StakeholderExpectation
    template_name = "context/expectation_confirm_delete_modal.html"
    permission_required = "context.expectation.delete"

    def get_success_url(self):
        return reverse("context:stakeholder-detail", kwargs={"pk": self.object.stakeholder_id})

    def form_valid(self, form):
        """Delete and, from the dialog, close it and reload the page of the stakeholder."""
        self.object = self.get_object()
        success_url = self.get_success_url()
        self.object.delete()
        if self.request.headers.get("HX-Request") == "true":
            return HttpResponse(status=204, headers={"HX-Trigger": "formSaved"})
        return redirect(success_url)


# ── Stakeholder feedback ───────────────────────────────────

FEEDBACK_FILTER_GROUPS = [
    {"param": "status", "field": "status", "label": _l("Handling"), "options": FeedbackStatus.choices},
    {"param": "channel", "field": "channel", "label": _l("Channel"), "options": FeedbackChannel.choices},
    {"param": "severity", "field": "severity", "label": _l("Severity"), "options": FeedbackSeverity.choices},
]
FEEDBACK_TEXT_FILTERS = [
    {"param": "subject", "field": "subject", "label": _l("Subject")},
]
FEEDBACK_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "subject", "label": _l("Subject"), "always": True},
    {"key": "received", "label": _l("Received date")},
    {"key": "severity", "label": _l("Severity")},
    {"key": "handling", "label": _l("Handling")},
    {"key": "status", "label": _l("Status")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]
FEEDBACK_SORTABLE_FIELDS = {
    "reference": "reference",
    "subject": "subject",
    "received_date": "received_date",
    "severity": "severity",
    "handling": "status",
    "workflow_state": "workflow_state",
}


class _FeedbackQuerysetMixin:
    def get_queryset(self):
        qs = super().get_queryset().select_related("stakeholder").prefetch_related("scopes")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class StakeholderFeedbackListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, _FeedbackQuerysetMixin, SortableListMixin, ListView,
):
    model = StakeholderFeedback
    permission_required = "context.stakeholder_feedback.read"
    template_name = "context/feedback_list.html"
    context_object_name = "feedback_items"
    status_field = "status"
    filter_groups = FEEDBACK_FILTER_GROUPS
    text_filters = FEEDBACK_TEXT_FILTERS
    columns = FEEDBACK_COLUMNS
    paginate_by = 50
    sortable_fields = FEEDBACK_SORTABLE_FIELDS
    default_sort = "received_date"
    default_sort_order = "desc"
    search_fields = ["reference", "subject", "stakeholder__name"]


class StakeholderFeedbackTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    ScopeFilterMixin, _FeedbackQuerysetMixin, SortableListMixin, ListView,
):
    model = StakeholderFeedback
    permission_required = "context.stakeholder_feedback.read"
    template_name = "context/feedback_table_body.html"
    context_object_name = "feedback_items"
    filter_groups = FEEDBACK_FILTER_GROUPS
    text_filters = FEEDBACK_TEXT_FILTERS
    sortable_fields = FEEDBACK_SORTABLE_FIELDS
    default_sort = "received_date"
    default_sort_order = "desc"
    search_fields = ["reference", "subject", "stakeholder__name"]


class StakeholderFeedbackDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "context:feedback-update"
    edit_permission = "context.stakeholder_feedback.update"
    model = StakeholderFeedback
    permission_required = "context.stakeholder_feedback.read"
    template_name = "context/feedback_detail.html"
    context_object_name = "feedback"

    def get_queryset(self):
        return super().get_queryset().select_related("stakeholder")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        # What it is linked to, within the reader's scopes.
        ctx["stakeholder_in_reach"] = get_scoped_object_or_none(user, Stakeholder, pk=self.object.stakeholder_id)
        ctx["linked_issues"] = scoped_queryset(user, self.object.linked_issues.all())
        ctx["linked_expectations"] = self.object.linked_expectations.select_related("stakeholder")
        return ctx


class _FeedbackForm:
    model = StakeholderFeedback
    template_name = "context/feedback_form.html"
    modal_template_name = "context/feedback_form_modal.html"
    modal_title_create = _l("New feedback")
    modal_title_update = _l("Edit feedback")
    success_url = reverse_lazy("context:feedback-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class StakeholderFeedbackCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, _FeedbackForm, HtmxFormMixin, CreatedByMixin, CreateView,
):
    """A feedback, opened from the register or from the page of its stakeholder (``?stakeholder=<id>``)."""

    permission_required = "context.stakeholder_feedback.create"
    form_class = StakeholderFeedbackCreateForm

    def get_initial(self):
        initial = super().get_initial()
        # The stakeholder it is opened from is the answer, when the user may reach it.
        pk = parse_uuid(self.request.GET.get("stakeholder"))
        stakeholder = get_scoped_object_or_none(self.request.user, Stakeholder, pk=pk) if pk else None
        if stakeholder is not None:
            initial["stakeholder"] = stakeholder.pk
        return initial


class StakeholderFeedbackUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, _FeedbackForm, HtmxFormMixin, ScopeFilterMixin, UpdateView,
):
    permission_required = "context.stakeholder_feedback.update"
    form_class = StakeholderFeedbackUpdateForm


class StakeholderFeedbackDeleteView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, DeleteView):
    model = StakeholderFeedback
    permission_required = "context.stakeholder_feedback.delete"
    template_name = "context/confirm_delete.html"
    success_url = reverse_lazy("context:feedback-list")


# ── Objective ───────────────────────────────────────────────

OBJECTIVE_FILTER_GROUPS = [
    {"param": "status", "field": "status", "label": _l("Status"), "options": ObjectiveStatus.choices},
    {"param": "category", "field": "category", "label": _l("Category"), "options": ObjectiveCategory.choices},
]
OBJECTIVE_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Title")},
]
OBJECTIVE_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Title"), "always": True},
    {"key": "owner", "label": _l("Owner")},
    {"key": "progress", "label": _l("Progress")},
    {"key": "status", "label": _l("Status")},
    {"key": "target_date", "label": _l("Target date")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class ObjectiveListView(LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Objective
    permission_required = "context.objective.read"
    template_name = "context/objective_list.html"
    context_object_name = "objectives"
    status_field = "status"
    filter_groups = OBJECTIVE_FILTER_GROUPS
    text_filters = OBJECTIVE_TEXT_FILTERS
    columns = OBJECTIVE_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "category": "category",
        "progress": "progress_percentage",
        "workflow_state": "workflow_state",
        "target_date": "target_date",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes").select_related("owner")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class ObjectiveDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "context:objective-update"
    edit_permission = "context.objective.update"
    model = Objective
    permission_required = "context.objective.read"
    template_name = "context/objective_detail.html"
    context_object_name = "objective"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        ctx["linked_controls"] = linked_controls(self.object, user)
        # What it is linked to, within the reader's scopes.
        ctx["related_issues"] = scoped_queryset(user, self.object.related_issues.all())
        ctx["related_stakeholders"] = scoped_queryset(user, self.object.related_stakeholders.all())
        ctx["sub_objectives"] = scoped_queryset(user, self.object.children.all())
        parent = self.object.parent_objective
        ctx["parent_objective"] = (
            get_scoped_object_or_none(user, Objective, pk=parent.pk) if parent is not None else None
        )
        return ctx


class ObjectiveCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Objective
    permission_required = "context.objective.create"
    form_class = ObjectiveCreateForm
    template_name = "context/objective_form.html"
    modal_template_name = "context/objective_form_modal.html"
    modal_title_create = _l("New objective")
    modal_title_update = _l("Edit objective")
    success_url = reverse_lazy("context:objective-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        """Opened from an issue (``?issue=``), the objective answers that issue."""
        initial = super().get_initial()
        issue = get_scoped_object_or_none(self.request.user, Issue, pk=parse_uuid(self.request.GET.get("issue")))
        # A link targets a record its lifecycle makes linkable : a draft issue
        # is not answered yet.
        if issue is not None and issue.is_linkable:
            initial["related_issues"] = [issue.pk]
        return initial


class ObjectiveUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = Objective
    permission_required = "context.objective.update"
    form_class = ObjectiveUpdateForm
    template_name = "context/objective_form.html"
    modal_template_name = "context/objective_form_modal.html"
    modal_title_create = _l("New objective")
    modal_title_update = _l("Edit objective")
    success_url = reverse_lazy("context:objective-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ObjectiveDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Objective
    permission_required = "context.objective.delete"
    template_name = "context/confirm_delete.html"
    success_url = reverse_lazy("context:objective-list")


# ── SWOT ────────────────────────────────────────────────────

SWOT_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": WORKFLOW_STATUS_OPTIONS},
]
SWOT_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Title")},
]
SWOT_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Title"), "always": True},
    {"key": "items", "label": _l("Items")},
    {"key": "date", "label": _l("Analysis date")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class SwotListView(LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = SwotAnalysis
    permission_required = "context.swot.read"
    template_name = "context/swot_list.html"
    context_object_name = "analyses"
    filter_groups = SWOT_FILTER_GROUPS
    text_filters = SWOT_TEXT_FILTERS
    columns = SWOT_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "date": "analysis_date",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().annotate(
            strength_count=Count("items", filter=Q(items__quadrant="strength")),
            weakness_count=Count("items", filter=Q(items__quadrant="weakness")),
            opportunity_count=Count("items", filter=Q(items__quadrant="opportunity")),
            threat_count=Count("items", filter=Q(items__quadrant="threat")),
            strategy_count=Count("strategies"),
        )
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class SwotDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "context:swot-update"
    edit_permission = "context.swot.update"
    model = SwotAnalysis
    permission_required = "context.swot.read"
    template_name = "context/swot_detail.html"
    context_object_name = "analysis"

    def get_queryset(self):
        return super().get_queryset().prefetch_related("items", "strategies")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        items = list(self.object.items.all())
        ctx["items"] = items
        ctx["strengths"] = [i for i in items if i.quadrant == "strength"]
        ctx["weaknesses"] = [i for i in items if i.quadrant == "weakness"]
        ctx["opportunities"] = [i for i in items if i.quadrant == "opportunity"]
        ctx["threats"] = [i for i in items if i.quadrant == "threat"]
        # One entry per quadrant, in SWOT order (internal factors first): its
        # items, the badge variant and letter that identify it (S1, W2...,
        # the same numbering as the strategy matrix) and its empty message.
        ctx["quadrants"] = [
            {"value": value, "label": label, "variant": variant, "icon": icon,
             "letter": letter, "items": ctx[key], "empty_msg": empty_msg}
            for value, label, variant, icon, letter, key, empty_msg in (
                ("strength", _("Strengths"), "success", "shield-check", "S", "strengths",
                 _("No strengths identified yet")),
                ("weakness", _("Weaknesses"), "danger", "exclamation-triangle", "W", "weaknesses",
                 _("No weaknesses identified yet")),
                ("opportunity", _("Opportunities"), "accent", "rocket-takeoff", "O", "opportunities",
                 _("No opportunities identified yet")),
                ("threat", _("Threats"), "warning", "lightning", "T", "threats",
                 _("No threats identified yet")),
            )
        ]
        strategies = list(self.object.strategies.all())
        ctx["strategies_so"] = [s for s in strategies if s.quadrant == "so"]
        ctx["strategies_st"] = [s for s in strategies if s.quadrant == "st"]
        ctx["strategies_wo"] = [s for s in strategies if s.quadrant == "wo"]
        ctx["strategies_wt"] = [s for s in strategies if s.quadrant == "wt"]
        ctx["strategy_count"] = len(strategies)
        return ctx


class SwotCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = SwotAnalysis
    permission_required = "context.swot.create"
    form_class = SwotAnalysisCreateForm
    template_name = "context/swot_form.html"
    modal_template_name = "context/swot_form_modal.html"
    modal_title_create = _l("New SWOT analysis")
    modal_title_update = _l("Edit SWOT analysis")
    success_url = reverse_lazy("context:swot-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class SwotUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = SwotAnalysis
    permission_required = "context.swot.update"
    form_class = SwotAnalysisUpdateForm
    template_name = "context/swot_form.html"
    modal_template_name = "context/swot_form_modal.html"
    modal_title_create = _l("New SWOT analysis")
    modal_title_update = _l("Edit SWOT analysis")
    success_url = reverse_lazy("context:swot-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class SwotDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = SwotAnalysis
    permission_required = "context.swot.delete"
    template_name = "context/confirm_delete.html"
    success_url = reverse_lazy("context:swot-list")


class SwotItemCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    model = SwotItem
    permission_required = "context.swot.create"
    form_class = SwotItemForm
    template_name = "context/swot_item_form_modal.html"

    def dispatch(self, request, *args, **kwargs):
        self.analysis = get_scoped_object_or_404(request.user, SwotAnalysis, pk=kwargs["analysis_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        quadrant = self.request.GET.get("quadrant")
        if quadrant:
            initial["quadrant"] = quadrant
        return initial

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["analysis"] = self.analysis
        ctx["modal_title"] = _("New SWOT item")
        return ctx

    def form_valid(self, form):
        form.instance.swot_analysis = self.analysis
        form.save()
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshItems"})

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form))


class SwotItemUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    model = SwotItem
    permission_required = "context.swot.update"
    form_class = SwotItemForm
    template_name = "context/swot_item_form_modal.html"

    def dispatch(self, request, *args, **kwargs):
        self.analysis = get_scoped_object_or_404(request.user, SwotAnalysis, pk=kwargs["analysis_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["analysis"] = self.analysis
        ctx["modal_title"] = _("Edit SWOT item")
        return ctx

    def form_valid(self, form):
        form.save()
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshItems"})

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form))


class SwotItemDeleteView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "context.swot.delete"

    def post(self, request, analysis_pk, pk):
        item = get_scoped_object_or_404(request.user, SwotItem, pk=pk, swot_analysis_id=analysis_pk)
        item.delete()
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshItems"})


class SwotStrategyCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    model = SwotStrategy
    permission_required = "context.swot.create"
    form_class = SwotStrategyForm
    template_name = "context/swot_strategy_form_modal.html"

    def dispatch(self, request, *args, **kwargs):
        self.analysis = get_scoped_object_or_404(request.user, SwotAnalysis, pk=kwargs["analysis_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        quadrant = self.request.GET.get("quadrant")
        if quadrant:
            initial["quadrant"] = quadrant
        return initial

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["analysis"] = self.analysis
        ctx["modal_title"] = _("New strategy")
        return ctx

    def form_valid(self, form):
        form.instance.swot_analysis = self.analysis
        form.save()
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshItems"})

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form))


class SwotStrategyUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    model = SwotStrategy
    permission_required = "context.swot.update"
    form_class = SwotStrategyForm
    template_name = "context/swot_strategy_form_modal.html"

    def dispatch(self, request, *args, **kwargs):
        self.analysis = get_scoped_object_or_404(request.user, SwotAnalysis, pk=kwargs["analysis_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["analysis"] = self.analysis
        ctx["modal_title"] = _("Edit strategy")
        return ctx

    def form_valid(self, form):
        form.save()
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshItems"})

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form))


class SwotStrategyDeleteView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "context.swot.delete"

    def post(self, request, analysis_pk, pk):
        strategy = get_scoped_object_or_404(request.user, SwotStrategy, pk=pk, swot_analysis_id=analysis_pk)
        strategy.delete()
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshItems"})


# ── Responsibility (nested under Role) ──────────────────────

class ResponsibilityCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    model = Responsibility
    permission_required = "context.role.update"
    form_class = ResponsibilityForm
    template_name = "context/responsibility_form_modal.html"

    def dispatch(self, request, *args, **kwargs):
        self.role = get_scoped_object_or_404(request.user, Role, pk=kwargs["role_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["role"] = self.role
        ctx["modal_title"] = _("New responsibility")
        return ctx

    def form_valid(self, form):
        form.instance.role = self.role
        form.save()
        self.role.send_back_to_draft()
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshItems"})

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form))


class ResponsibilityUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    model = Responsibility
    permission_required = "context.role.update"
    form_class = ResponsibilityForm
    template_name = "context/responsibility_form_modal.html"

    def dispatch(self, request, *args, **kwargs):
        self.role = get_scoped_object_or_404(request.user, Role, pk=kwargs["role_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return Responsibility.objects.filter(role_id=self.kwargs["role_pk"])

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["role"] = self.role
        ctx["modal_title"] = _("Edit responsibility")
        return ctx

    def form_valid(self, form):
        form.save()
        self.role.send_back_to_draft()
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshItems"})

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form))


class ResponsibilityDeleteView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "context.role.update"

    def post(self, request, role_pk, pk):
        role = get_scoped_object_or_404(request.user, Role, pk=role_pk)
        responsibility = get_scoped_object_or_404(request.user, Responsibility, pk=pk, role_id=role_pk)
        responsibility.delete()
        role.send_back_to_draft()
        return HttpResponse(status=204, headers={"HX-Trigger": "refreshItems"})


# ── Role ────────────────────────────────────────────────────

ROLE_FILTER_GROUPS = [
    {"param": "type", "field": "type", "label": _l("Type"), "options": RoleType.choices},
    {"param": "status", "field": "status", "label": _l("Status"), "options": RoleStatus.choices},
]
ROLE_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Title")},
]
ROLE_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Title"), "always": True},
    {"key": "type", "label": _l("Type")},
    {"key": "users", "label": _l("Users")},
    {"key": "responsibilities", "label": _l("Responsibilities")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class RoleListView(LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Role
    permission_required = "context.role.read"
    template_name = "context/role_list.html"
    context_object_name = "roles"
    status_field = "status"
    filter_groups = ROLE_FILTER_GROUPS
    text_filters = ROLE_TEXT_FILTERS
    columns = ROLE_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "type": "type",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().annotate(
            user_count=Count("assigned_users", distinct=True),
            responsible_count=Count("responsibilities", filter=Q(responsibilities__raci_type="responsible"), distinct=True),
            accountable_count=Count("responsibilities", filter=Q(responsibilities__raci_type="accountable"), distinct=True),
            consulted_count=Count("responsibilities", filter=Q(responsibilities__raci_type="consulted"), distinct=True),
            informed_count=Count("responsibilities", filter=Q(responsibilities__raci_type="informed"), distinct=True),
        ).prefetch_related("assigned_users")  # the avatars of every row, in one query
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class RoleDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "context:role-update"
    edit_permission = "context.role.update"
    model = Role
    permission_required = "context.role.read"
    template_name = "context/role_detail.html"
    context_object_name = "role"

    def get_queryset(self):
        return super().get_queryset().prefetch_related(
            "responsibilities", "assigned_users"
        )


class RoleCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Role
    permission_required = "context.role.create"
    form_class = RoleCreateForm
    template_name = "context/role_form.html"
    modal_template_name = "context/role_form_modal.html"
    modal_title_create = _l("New role")
    modal_title_update = _l("Edit role")
    success_url = reverse_lazy("context:role-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class RoleUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = Role
    permission_required = "context.role.update"
    form_class = RoleUpdateForm
    template_name = "context/role_form.html"
    modal_template_name = "context/role_form_modal.html"
    modal_title_create = _l("New role")
    modal_title_update = _l("Edit role")
    success_url = reverse_lazy("context:role-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class RoleDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Role
    permission_required = "context.role.delete"
    template_name = "context/confirm_delete.html"
    success_url = reverse_lazy("context:role-list")


# ── Activity ────────────────────────────────────────────────

ACTIVITY_FILTER_GROUPS = [
    {"param": "criticality", "field": "criticality", "label": _l("Criticality"), "options": Criticality.choices},
    {"param": "status", "field": "status", "label": _l("Status"), "options": ActivityStatus.choices},
]
ACTIVITY_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Name")},
]
ACTIVITY_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "criticality", "label": _l("Criticality")},
    {"key": "owner", "label": _l("Owner")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class ActivityListView(LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Activity
    permission_required = "context.activity.read"
    template_name = "context/activity_list.html"
    context_object_name = "activities"
    status_field = "status"
    filter_groups = ACTIVITY_FILTER_GROUPS
    text_filters = ACTIVITY_TEXT_FILTERS
    columns = ACTIVITY_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "type": "type",
        "criticality": "criticality",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes").select_related("owner", "parent_activity")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class ActivityDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "context:activity-update"
    edit_permission = "context.activity.update"
    model = Activity
    permission_required = "context.activity.read"
    template_name = "context/activity_detail.html"
    context_object_name = "activity"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        # What it is linked to, within the reader's scopes.
        ctx["sub_activities"] = scoped_queryset(user, self.object.children.all())
        ctx["related_objectives"] = scoped_queryset(user, self.object.related_objectives.all())
        ctx["related_stakeholders"] = scoped_queryset(user, self.object.related_stakeholders.all())
        ctx["essential_assets"] = scoped_queryset(user, self.object.essential_assets.all())
        parent = self.object.parent_activity
        ctx["parent_activity"] = (
            get_scoped_object_or_none(user, Activity, pk=parent.pk) if parent is not None else None
        )
        from continuity.integrations import continuity_card_context

        ctx["continuity"] = continuity_card_context(user, activity=self.object)
        return ctx


class ActivityCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Activity
    permission_required = "context.activity.create"
    form_class = ActivityCreateForm
    template_name = "context/activity_form.html"
    modal_template_name = "context/activity_form_modal.html"
    modal_title_create = _l("New activity")
    modal_title_update = _l("Edit activity")
    success_url = reverse_lazy("context:activity-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ActivityUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = Activity
    permission_required = "context.activity.update"
    form_class = ActivityUpdateForm
    template_name = "context/activity_form.html"
    modal_template_name = "context/activity_form_modal.html"
    modal_title_create = _l("New activity")
    modal_title_update = _l("Edit activity")
    success_url = reverse_lazy("context:activity-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ActivityDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Activity
    permission_required = "context.activity.delete"
    template_name = "context/confirm_delete.html"
    success_url = reverse_lazy("context:activity-list")


# ── Table body views (HTMX partial refresh) ───────────────

class ScopeTableBodyView(LoginRequiredMixin, PermissionRequiredMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Scope
    permission_required = "context.scope.read"
    template_name = "context/scope_table_body.html"
    context_object_name = "scopes"
    paginate_by = None
    sortable_fields = ScopeListView.sortable_fields
    default_sort = ScopeListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = SCOPE_FILTER_GROUPS
    text_filters = SCOPE_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().select_related("parent_scope").prefetch_related("tags")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["scopes"] = ScopeListView._build_tree(list(ctx["scopes"]))
        return ctx


class IssueTableBodyView(LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Issue
    permission_required = "context.issue.read"
    template_name = "context/issue_table_body.html"
    context_object_name = "issues"
    paginate_by = 50
    sortable_fields = IssueListView.sortable_fields
    default_sort = IssueListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = ISSUE_FILTER_GROUPS
    text_filters = ISSUE_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class StakeholderTableBodyView(LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Stakeholder
    permission_required = "context.stakeholder.read"
    template_name = "context/stakeholder_table_body.html"
    context_object_name = "stakeholders"
    paginate_by = 50
    sortable_fields = StakeholderListView.sortable_fields
    default_sort = StakeholderListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = STAKEHOLDER_FILTER_GROUPS
    text_filters = STAKEHOLDER_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class ObjectiveTableBodyView(LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Objective
    permission_required = "context.objective.read"
    template_name = "context/objective_table_body.html"
    context_object_name = "objectives"
    paginate_by = 50
    sortable_fields = ObjectiveListView.sortable_fields
    default_sort = ObjectiveListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = OBJECTIVE_FILTER_GROUPS
    text_filters = OBJECTIVE_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes").select_related("owner")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class SwotTableBodyView(LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = SwotAnalysis
    permission_required = "context.swot.read"
    template_name = "context/swot_table_body.html"
    context_object_name = "analyses"
    paginate_by = 50
    sortable_fields = SwotListView.sortable_fields
    default_sort = SwotListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = SWOT_FILTER_GROUPS
    text_filters = SWOT_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().annotate(
            strength_count=Count("items", filter=Q(items__quadrant="strength")),
            weakness_count=Count("items", filter=Q(items__quadrant="weakness")),
            opportunity_count=Count("items", filter=Q(items__quadrant="opportunity")),
            threat_count=Count("items", filter=Q(items__quadrant="threat")),
            strategy_count=Count("strategies"),
        )
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class RoleTableBodyView(LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Role
    permission_required = "context.role.read"
    template_name = "context/role_table_body.html"
    context_object_name = "roles"
    paginate_by = 50
    sortable_fields = RoleListView.sortable_fields
    default_sort = RoleListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = ROLE_FILTER_GROUPS
    text_filters = ROLE_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().annotate(
            user_count=Count("assigned_users", distinct=True),
            responsible_count=Count("responsibilities", filter=Q(responsibilities__raci_type="responsible"), distinct=True),
            accountable_count=Count("responsibilities", filter=Q(responsibilities__raci_type="accountable"), distinct=True),
            consulted_count=Count("responsibilities", filter=Q(responsibilities__raci_type="consulted"), distinct=True),
            informed_count=Count("responsibilities", filter=Q(responsibilities__raci_type="informed"), distinct=True),
        ).prefetch_related("assigned_users")  # the avatars of every row, in one query
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class ActivityTableBodyView(LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Activity
    permission_required = "context.activity.read"
    template_name = "context/activity_table_body.html"
    context_object_name = "activities"
    paginate_by = 50
    sortable_fields = ActivityListView.sortable_fields
    default_sort = ActivityListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = ACTIVITY_FILTER_GROUPS
    text_filters = ACTIVITY_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes").select_related("owner", "parent_activity")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


@login_required
@require_POST
def tag_create_inline(request):
    """Create (or retrieve) a tag via AJAX and return its id/name as JSON."""
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    name = (data.get("name") or "").strip()
    if not name:
        return JsonResponse({"error": "Name is required"}, status=400)

    tag, _created = Tag.objects.get_or_create(
        name__iexact=name,
        defaults={"name": name},
    )
    return JsonResponse({"id": str(tag.id), "name": tag.name})


class TagListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    model = Tag
    permission_required = "context.scope.read"
    template_name = "context/tag_list.html"
    context_object_name = "tags"
    paginate_by = 50

    def get_queryset(self):
        from django.db.models.fields.related import ManyToManyRel

        # Usage of every tag, one grouped query per tagged model : counting
        # relation by relation for each tag cost (tags x models) queries.
        usage_by_tag = {}
        for field in Tag._meta.get_fields():
            if not isinstance(field, ManyToManyRel):
                continue
            tag_column = field.field.m2m_reverse_field_name()
            model_name = str(field.related_model._meta.verbose_name_plural)
            counts = (
                field.through._default_manager
                .values_list(f"{tag_column}_id")
                .annotate(n=Count("pk"))
            )
            for tag_id, count in counts:
                usage_by_tag.setdefault(tag_id, []).append((model_name, count))

        tags = list(Tag.objects.all())
        for tag in tags:
            tag.usage = usage_by_tag.get(tag.pk, [])
            tag.usage_total = sum(c for _, c in tag.usage)
            tag.as_list = [tag]  # for {% tag_list %}, which renders a sequence
        return tags


class TagUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, UpdateView):
    model = Tag
    permission_required = "context.scope.update"
    template_name = "context/tag_form.html"
    modal_title_create = _l("Edit tag")
    modal_title_update = _l("Edit tag")
    success_url = reverse_lazy("context:tag-list")

    def get_form_class(self):
        from .forms import TagForm
        return TagForm


class TagDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Tag
    permission_required = "context.scope.delete"
    template_name = "context/confirm_delete.html"
    success_url = reverse_lazy("context:tag-list")


# ── Indicators ─────────────────────────────────────────────

MAX_DASHBOARD_INDICATORS = 10


@login_required
@require_POST
def dashboard_indicator_toggle(request):
    """Toggle an indicator on/off the dashboard (AJAX)."""
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    # A valid-JSON non-object body (123, [1], "x") has no .get; guard before use.
    if not isinstance(data, dict):
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    raw_id = data.get("indicator_id", "")
    indicator_id = parse_uuid(raw_id if isinstance(raw_id, str) else "")
    if indicator_id is None:
        return JsonResponse({"error": "indicator_id is required"}, status=400)
    indicator_id = str(indicator_id)

    # Verify the indicator exists, among those the user may reach
    if get_scoped_object_or_none(request.user, Indicator, pk=indicator_id) is None:
        return JsonResponse({"error": "Indicator not found"}, status=404)

    user = request.user
    pinned = list(user.dashboard_indicators or [])

    if indicator_id in pinned:
        pinned.remove(indicator_id)
        action = "removed"
    else:
        if len(pinned) >= MAX_DASHBOARD_INDICATORS:
            return JsonResponse(
                {"error": _("Maximum %d indicators on the dashboard.") % MAX_DASHBOARD_INDICATORS},
                status=400,
            )
        pinned.append(indicator_id)
        action = "added"

    user.dashboard_indicators = pinned
    user.save(update_fields=["dashboard_indicators"])
    return JsonResponse({"action": action, "pinned": pinned})


@login_required
@require_POST
def dashboard_indicator_chart_toggle(request):
    """Toggle sparkline visibility for a single indicator (AJAX)."""
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    # A valid-JSON non-object body (123, [1], "x") has no .get; guard before use.
    if not isinstance(data, dict):
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    raw_id = data.get("indicator_id", "")
    indicator_id = raw_id.strip() if isinstance(raw_id, str) else ""
    if not indicator_id:
        return JsonResponse({"error": "indicator_id is required"}, status=400)

    user = request.user
    chart_ids = list(user.dashboard_indicator_charts or [])

    if indicator_id in chart_ids:
        chart_ids.remove(indicator_id)
        action = "hidden"
    else:
        chart_ids.append(indicator_id)
        action = "shown"

    user.dashboard_indicator_charts = chart_ids
    user.save(update_fields=["dashboard_indicator_charts"])
    return JsonResponse({"action": action, "chart_ids": chart_ids})


def _attach_indicator_sparklines(indicators, limit=20):
    """Attach ``sparkline_data`` (chronological numeric values) and ``spark_trend``
    to each number indicator, for the per-row mini chart in the list.

    Relies on the ``measurements`` relation being prefetched (newest first) so it
    does not issue a query per row.
    """
    for ind in indicators:
        data = []
        trend = None
        if ind.format == "number":
            measurements = list(ind.measurements.all())[:limit]  # cached, newest first
            for m in reversed(measurements):
                try:
                    data.append(float(m.value))
                except (ValueError, TypeError):
                    continue
            if len(measurements) >= 2:
                try:
                    diff = float(measurements[0].value) - float(measurements[1].value)
                    trend = "up" if diff > 0 else "down" if diff < 0 else "stable"
                except (ValueError, TypeError):
                    pass
        ind.sparkline_data = data
        ind.spark_trend = trend
    return indicators


INDICATOR_FILTER_GROUPS = [
    {"param": "status", "field": "status", "label": _l("Status"), "options": IndicatorStatus.choices},
]
INDICATOR_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Title")},
]
INDICATOR_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Title"), "always": True},
    {"key": "current_value", "label": _l("Current value")},
    {"key": "trend", "label": _l("Trend")},
    {"key": "collection", "label": _l("Collection")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class IndicatorListView(LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin, AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Indicator
    permission_required = "context.indicator.read"
    template_name = "context/indicator_list.html"
    context_object_name = "indicators"
    status_field = "status"
    filter_groups = INDICATOR_FILTER_GROUPS
    text_filters = INDICATOR_TEXT_FILTERS
    columns = INDICATOR_COLUMNS
    paginate_by = 50
    indicator_type = None
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "format": "format",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related(
            "scopes",
            Prefetch("measurements", queryset=IndicatorMeasurement.objects.order_by("-recorded_at")),
        )
        if self.indicator_type:
            qs = qs.filter(indicator_type=self.indicator_type)
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["indicator_type"] = self.indicator_type
        ctx["nav_key"] = (
            "context:indicator-technical-list"
            if str(self.indicator_type) == "technical"
            else "context:indicator-organizational-list"
        )
        _attach_indicator_sparklines(ctx["indicators"])
        return ctx


class IndicatorTableBodyView(LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView):
    model = Indicator
    permission_required = "context.indicator.read"
    template_name = "context/indicator_table_body.html"
    context_object_name = "indicators"
    paginate_by = 50
    sortable_fields = IndicatorListView.sortable_fields
    default_sort = IndicatorListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = INDICATOR_FILTER_GROUPS
    text_filters = INDICATOR_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related(
            "scopes",
            Prefetch("measurements", queryset=IndicatorMeasurement.objects.order_by("-recorded_at")),
        )
        indicator_type = self.request.GET.get("indicator_type")
        if indicator_type:
            qs = qs.filter(indicator_type=indicator_type)
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # The empty register offers the creation of its own type.
        ctx["indicator_type"] = self.request.GET.get("indicator_type") or ""
        _attach_indicator_sparklines(ctx["indicators"])
        return ctx


class IndicatorDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "context:indicator-update"
    edit_permission = "context.indicator.update"
    model = Indicator
    permission_required = "context.indicator.read"
    template_name = "context/indicator_detail.html"
    context_object_name = "indicator"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        # What it is linked to, within the reader's scopes.
        ctx["linked_objectives"] = scoped_queryset(user, self.object.linked_objectives.all())
        ctx["linked_requirements"] = scoped_queryset(user, self.object.linked_requirements.all())
        ctx["can_delete_indicator"] = user.has_perm("context.indicator.delete")
        ctx["measurements"] = self.object.measurements.select_related("recorded_by")[:50]
        ctx["measurement_form"] = IndicatorMeasurementForm(
            indicator_format=self.object.format,
        )
        ctx["nav_key"] = (
            "context:indicator-technical-list"
            if str(self.object.indicator_type) == "technical"
            else "context:indicator-organizational-list"
        )
        return ctx


def _indicator_list_url_name(indicator_type):
    """The list (and sidebar entry) of an indicator type."""
    if str(indicator_type) == IndicatorType.TECHNICAL:
        return "context:indicator-technical-list"
    return "context:indicator-organizational-list"


class IndicatorCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Indicator
    permission_required = "context.indicator.create"
    form_class = IndicatorCreateForm
    template_name = "context/indicator_form.html"
    modal_template_name = "context/indicator_form_modal.html"
    modal_title_create = _l("New indicator")
    modal_title_update = _l("Edit indicator")
    land_on_record = True
    indicator_type = None

    def get_success_url(self):
        return reverse_lazy("context:indicator-detail", kwargs={"pk": self.object.pk})

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["indicator_type"] = self.indicator_type
        if not self._is_htmx():
            # Full-page fallback: Cancel and the breadcrumb lead to the list
            # of this indicator type (success_url is the new detail page).
            ctx["form_nav"] = _indicator_list_url_name(self.indicator_type)
            ctx["cancel_url"] = reverse(ctx["form_nav"])
        return ctx

    def form_valid(self, form):
        form.instance.indicator_type = self.indicator_type
        return super().form_valid(form)


class PredefinedIndicatorCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Indicator
    permission_required = "context.indicator.create"
    form_class = PredefinedIndicatorCreateForm
    template_name = "context/indicator_predefined_form.html"
    modal_template_name = "context/indicator_predefined_form_modal.html"
    modal_title_create = _l("New predefined indicator")
    modal_title_update = _l("Edit predefined indicator")
    land_on_record = True

    def get_success_url(self):
        return reverse_lazy("context:indicator-detail", kwargs={"pk": self.object.pk})

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if not self._is_htmx():
            # Predefined indicators are organizational (see form_valid).
            ctx["form_nav"] = _indicator_list_url_name(IndicatorType.ORGANIZATIONAL)
            ctx["cancel_url"] = reverse(ctx["form_nav"])
        return ctx

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        form.instance.is_internal = True
        form.instance.indicator_type = IndicatorType.ORGANIZATIONAL
        form.instance.collection_method = CollectionMethod.INTERNAL
        # Auto-determine format and unit from source
        source = form.instance.internal_source
        fmt, unit = PREDEFINED_SOURCE_FORMAT.get(source, ("number", ""))
        form.instance.format = fmt
        form.instance.unit = unit
        response = super().form_valid(form)
        # Trigger first measurement on creation
        value = self.object.compute_internal_value()
        if value is not None:
            self.object.record_measurement(
                value=value,
                recorded_by=self.request.user,
                notes=_("Initial measurement (automatic)."),
            )
        return response


class IndicatorUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = Indicator
    permission_required = "context.indicator.update"
    #: The form of an indicator someone reads; one Cairn computes takes the
    #: other (``get_form_class``). Both hold the sections its completeness names.
    form_class = IndicatorUpdateForm
    template_name = "context/indicator_form.html"
    modal_template_name = "context/indicator_form_modal.html"
    modal_title_create = _l("New indicator")
    modal_title_update = _l("Edit indicator")
    land_on_record = True

    def get_form_class(self):
        if self.object.is_internal:
            return PredefinedIndicatorUpdateForm
        return IndicatorUpdateForm

    def get_template_names(self):
        if self._is_htmx() and self.object.is_internal:
            return ["context/indicator_predefined_form_modal.html"]
        if self._is_htmx():
            return ["context/indicator_form_modal.html"]
        if self.object.is_internal:
            return ["context/indicator_predefined_form.html"]
        return ["context/indicator_form.html"]

    def get_success_url(self):
        return reverse_lazy("context:indicator-detail", kwargs={"pk": self.object.pk})

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["indicator_type"] = self.object.indicator_type
        if not self._is_htmx():
            # Full-page fallback: Cancel returns to the indicator, the
            # breadcrumb to the list of its type.
            ctx["form_nav"] = _indicator_list_url_name(self.object.indicator_type)
            ctx["cancel_url"] = reverse("context:indicator-detail", kwargs={"pk": self.object.pk})
        return ctx


class IndicatorDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Indicator
    permission_required = "context.indicator.delete"
    template_name = "context/confirm_delete.html"

    def get_success_url(self):
        indicator = self.get_object()
        if indicator.indicator_type == IndicatorType.TECHNICAL:
            return reverse_lazy("context:indicator-technical-list")
        return reverse_lazy("context:indicator-organizational-list")


class IndicatorRecordMeasurementView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Record a measurement for an indicator (manual)."""
    permission_required = "context.indicator.update"

    def post(self, request, pk):
        indicator = get_scoped_object_or_404(request.user, Indicator, pk=pk)
        form = IndicatorMeasurementForm(request.POST, indicator_format=indicator.format)
        if form.is_valid():
            indicator.record_measurement(
                value=form.cleaned_data["value"],
                recorded_by=request.user,
                notes=form.cleaned_data.get("notes", ""),
            )
            messages.success(request, _("Measurement recorded."))
        else:
            messages.error(request, _("Invalid measurement data."))
        return redirect("context:indicator-detail", pk=pk)


class IndicatorRefreshView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Trigger a refresh of a predefined indicator's value."""
    permission_required = "context.indicator.update"

    def post(self, request, pk):
        indicator = get_scoped_object_or_404(request.user, Indicator, pk=pk)
        if not indicator.is_internal:
            messages.error(request, _("This indicator is not a predefined indicator."))
            return redirect("context:indicator-detail", pk=pk)
        value = indicator.compute_internal_value()
        if value is not None:
            indicator.record_measurement(
                value=value,
                recorded_by=request.user,
                notes=_("Manual refresh."),
            )
            messages.success(request, _("Indicator refreshed."))
        else:
            messages.warning(request, _("Could not compute the indicator value."))
        return redirect("context:indicator-detail", pk=pk)
