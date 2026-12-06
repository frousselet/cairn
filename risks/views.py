# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from accounts.mixins import HistoryUrlMixin, LifecycleStepperMixin, ScopeFilterMixin
from accounts.views import PermissionRequiredMixin
from controls.integrations import linked_controls
from core.mixins import (
    AdvancedFilterMixin,
    ColumnPreferenceMixin,
    CompleteOnRecordMixin,
    HtmxFormMixin,
    ListSummaryMixin,
    PredefinedFilterMixin,
    SavedFilterMixin,
    SortableListMixin,
    TableBodyPaginatedMixin,
)
from core.query_params import parse_date_param, parse_uuid
from core.scoping import filter_queryset_by_scopes, get_scoped_object_or_404, get_scoped_object_or_none
from .constants import (
    AcceptanceStatus,
    AssessmentStatus,
    DEFAULT_IMPACT_SCALES,
    DEFAULT_LIKELIHOOD_SCALES,
    DEFAULT_RISK_LEVELS,
    DEFAULT_RISK_MATRIX,
    Methodology,
    RiskPriority,
    RiskStatus,
    Severity,
    ThreatStatus,
    ThreatType,
    TreatmentDecision,
    TreatmentPlanStatus,
    VulnerabilityCategory,
    VulnerabilityStatus,
)
from .views_ebios import build_ebios_stepper_context
from .forms import (
    ImpactFormSet,
    ISO27005RiskCreateForm,
    ISO27005RiskUpdateForm,
    LikelihoodFormSet,
    RiskAcceptanceCreateForm,
    RiskAcceptanceUpdateForm,
    RiskAssessmentCreateForm,
    RiskAssessmentUpdateForm,
    RiskCriteriaForm,
    RiskCreateForm,
    RiskUpdateForm,
    RiskLevelFormSet,
    RiskTreatmentPlanCreateForm,
    RiskTreatmentPlanUpdateForm,
    ThreatCreateForm,
    ThreatUpdateForm,
    TreatmentActionCreateForm,
    TreatmentActionUpdateForm,
    VulnerabilityCreateForm,
    VulnerabilityUpdateForm,
)
from .models import (
    ISO27005Risk,
    Risk,
    RiskAcceptance,
    RiskAssessment,
    RiskCriteria,
    RiskTreatmentPlan,
    Threat,
    TreatmentAction,
    Vulnerability,
)


def _text_color_for_bg(hex_color):
    """The label colour that reads on a cell of the risk matrix.

    The colour of a level is typed by an administrator : the label is chosen
    by its measured contrast (``core.colors.label_on``), not by a threshold on
    the brightness of the fill. That threshold put white on the default red
    (4.2:1 where 4.5:1 is asked), which only the near-black label clears.
    """
    from core.colors import label_on

    return label_on(hex_color)


# The four fills of a risk grid (brand guidelines, Colour) : one solid fill
# per band of severity, the same in both themes, the figures in --heat-ink.
HEAT_BANDS = ("low", "moderate", "high", "critical")


def heat_band(level, levels):
    """The heat band of a risk level among the ``levels`` of its criteria.

    The levels are spread over the four bands from the lowest to the highest :
    with four levels each takes its band, with three they take low, high and
    critical, with five the middle ones share moderate and high. A cell with
    no level (an unset matrix) is ``None`` and reads as not assessed.
    """
    ranked = sorted(set(levels))
    if level not in ranked:
        return None
    if len(ranked) == 1:
        return HEAT_BANDS[-1]
    position = ranked.index(level) / (len(ranked) - 1)
    return HEAT_BANDS[round(position * (len(HEAT_BANDS) - 1))]


def build_risk_matrix(risks_qs, criteria, likelihood_field, impact_field):
    """Build a risk matrix data structure for template rendering.

    Args:
        risks_qs: queryset of Risk objects
        criteria: RiskCriteria instance (with risk_matrix, scale_levels, risk_levels)
        likelihood_field: field name for likelihood on Risk (e.g. "current_likelihood")
        impact_field: field name for impact on Risk (e.g. "current_impact")

    Returns a dict with rows, impact_labels, risk_levels, has_data - or None.
    """
    if not criteria:
        return None

    likelihood_scales = list(
        criteria.scale_levels.filter(scale_type="likelihood").order_by("level")
    )
    impact_scales = list(
        criteria.scale_levels.filter(scale_type="impact").order_by("level")
    )
    if not likelihood_scales or not impact_scales:
        return None

    # Risk level index: int → {name, color}
    risk_level_map = {}
    for rl in criteria.risk_levels.all():
        risk_level_map[rl.level] = {"name": rl.name, "color": rl.color}

    # Count risks per (likelihood, impact) cell
    cell_counts = {}
    for risk in risks_qs:
        l_val = getattr(risk, likelihood_field, None)
        i_val = getattr(risk, impact_field, None)
        if l_val is not None and i_val is not None:
            cell_counts[(l_val, i_val)] = cell_counts.get((l_val, i_val), 0) + 1

    matrix = criteria.risk_matrix or {}

    # Rows: highest likelihood at top
    rows = []
    for ls in reversed(likelihood_scales):
        cells = []
        for im in impact_scales:
            matrix_key = f"{ls.level},{im.level}"
            rl_value = matrix.get(matrix_key)
            if rl_value is not None:
                rl_value = int(rl_value)
            rl_info = risk_level_map.get(rl_value, {})
            color = rl_info.get("color", "#e9ecef")
            count = cell_counts.get((ls.level, im.level), 0)
            cells.append({
                "likelihood": ls.level,
                "impact": im.level,
                "risk_level": rl_value,
                "heat": heat_band(rl_value, risk_level_map),
                "shape_key": f"{criteria.pk}:{likelihood_field}:{ls.level},{im.level}",
                "risk_level_name": rl_info.get("name", ""),
                "color": color,
                "text_color": _text_color_for_bg(color),
                "count": count,
            })
        rows.append({
            "level": ls.level,
            "name": ls.name,
            "cells": cells,
        })

    return {
        "rows": rows,
        "impact_labels": [{"level": im.level, "name": im.name} for im in impact_scales],
        "risk_levels": risk_level_map,
        "has_data": bool(cell_counts),
    }


def build_default_risk_matrix(risks_qs=None, likelihood_field="current_likelihood",
                              impact_field="current_impact"):
    """Default 5x5 matrix (ISO 27005) when no RiskCriteria is configured."""

    likelihood_scales = DEFAULT_LIKELIHOOD_SCALES
    impact_scales = DEFAULT_IMPACT_SCALES
    risk_levels = DEFAULT_RISK_LEVELS
    matrix_map = DEFAULT_RISK_MATRIX

    # Count risks per cell if queryset provided
    cell_counts = {}
    if risks_qs is not None:
        for risk in risks_qs:
            l_val = getattr(risk, likelihood_field, None)
            i_val = getattr(risk, impact_field, None)
            if l_val is not None and i_val is not None:
                cell_counts[(l_val, i_val)] = cell_counts.get((l_val, i_val), 0) + 1

    # Rows: highest likelihood at top
    rows = []
    for l_level, l_name in reversed(likelihood_scales):
        cells = []
        for i_level, _ in impact_scales:
            rl_value = matrix_map.get((l_level, i_level), 1)
            rl_info = risk_levels[rl_value]
            color = rl_info["color"]
            count = cell_counts.get((l_level, i_level), 0)
            cells.append({
                "likelihood": l_level,
                "impact": i_level,
                "risk_level": rl_value,
                "heat": heat_band(rl_value, risk_levels),
                "shape_key": f"default:{likelihood_field}:{l_level},{i_level}",
                "risk_level_name": rl_info["name"],
                "color": color,
                "text_color": _text_color_for_bg(color),
                "count": count,
            })
        rows.append({
            "level": l_level,
            "name": l_name,
            "cells": cells,
        })

    return {
        "rows": rows,
        "impact_labels": [{"level": i, "name": n} for i, n in impact_scales],
        "risk_levels": risk_levels,
        "has_data": bool(cell_counts),
    }


def build_risk_grid(risk):
    """The evaluation grid of one risk : its criteria's matrix and its marks.

    The grid of the assessment's criteria (the default 5 x 5 without one),
    with a pebble on the cells of the initial, current and residual
    evaluations, and the trajectory from the current to the residual cell.
    Returns ``None`` when no evaluation places the risk on the grid.
    """

    criteria = getattr(risk.assessment, "risk_criteria", None) if risk.assessment_id else None
    matrix = None
    if criteria is not None:
        matrix = build_risk_matrix([], criteria, "current_likelihood", "current_impact")
    if matrix is None:
        matrix = build_default_risk_matrix(None)
    marks = (
        ("initial", "1", _("Initial risk"),
         risk.initial_likelihood, risk.initial_impact),
        ("current", "2", _("Current risk"),
         risk.current_likelihood, risk.current_impact),
        ("residual", "3", _("Residual risk"),
         risk.residual_likelihood, risk.residual_impact),
    )
    rows = matrix["rows"]
    columns = len(matrix["impact_labels"])
    placed = {}
    for row_index, row in enumerate(rows):
        for column_index, cell in enumerate(row["cells"]):
            cell["shape_key"] = f"risk:{risk.pk}:{cell['likelihood']},{cell['impact']}"
            cell["marks"] = []
            for key, letter, name, likelihood, impact in marks:
                if likelihood == cell["likelihood"] and impact == cell["impact"]:
                    cell["marks"].append({"key": key, "letter": letter, "name": name})
                    placed[key] = (
                        (column_index + 0.5) / columns * 100,
                        (row_index + 0.5) / len(rows) * 100,
                    )
    if not placed:
        return None
    trajectory = None
    if "current" in placed and "residual" in placed and placed["current"] != placed["residual"]:
        (x1, y1), (x2, y2) = placed["current"], placed["residual"]
        trajectory = {"x1": f"{x1:.2f}", "y1": f"{y1:.2f}", "x2": f"{x2:.2f}", "y2": f"{y2:.2f}"}
    return {
        "rows": rows,
        "impact_labels": matrix["impact_labels"],
        "columns": columns,
        "trajectory": trajectory,
        "legend": [{"key": key, "letter": letter, "name": name} for key, letter, name, *_ in marks],
    }


def build_risk_treatment_flow(risks_qs, criteria=None):
    """Build Sankey flow data : current risk level -> residual risk level.

    Visualises how treatment moves each risk from its current (before
    treatment) severity level to its residual (after treatment) level, in the
    spirit of a cash-flow / Sankey diagram. Each link is one transition
    (current level -> residual level) weighted by the number of risks.

    Returns a JSON-serialisable dict ``{nodes, links, total}`` consumed by the
    ECharts sankey on the dashboard, or ``None`` when no risk carries both a
    current and a residual evaluation.
    """
    # Resolve each severity level -> {name, color} and the (likelihood, impact)
    # -> level matrix, from the configured criteria when available, otherwise
    # from the default 5-level ISO 27005 scale. Levels are derived from the
    # likelihood/impact pairs (mirroring the matrices) so the flow stays
    # consistent even when risks were saved without a criteria snapshot.
    level_info = {}
    matrix = None
    if criteria:
        for rl in criteria.risk_levels.all():
            level_info[rl.level] = {"name": str(rl.name), "color": rl.color}
        if criteria.risk_matrix:
            matrix = {
                key: int(val) for key, val in criteria.risk_matrix.items()
            }
    if not level_info:
        level_info = {
            lvl: {"name": str(info["name"]), "color": info["color"]}
            for lvl, info in DEFAULT_RISK_LEVELS.items()
        }
    if not matrix:
        matrix = {f"{l},{i}": lvl for (l, i), lvl in DEFAULT_RISK_MATRIX.items()}

    def level_of(likelihood, impact):
        if likelihood is None or impact is None:
            return None
        return matrix.get(f"{likelihood},{impact}")

    # Count transitions and per-column totals.
    flow = {}
    current_totals = {}
    residual_totals = {}
    for risk in risks_qs:
        cl = risk.current_risk_level or level_of(
            risk.current_likelihood, risk.current_impact
        )
        rl = risk.residual_risk_level or level_of(
            risk.residual_likelihood, risk.residual_impact
        )
        if cl is None or rl is None:
            continue
        flow[(cl, rl)] = flow.get((cl, rl), 0) + 1
        current_totals[cl] = current_totals.get(cl, 0) + 1
        residual_totals[rl] = residual_totals.get(rl, 0) + 1

    if not flow:
        return None

    default_color = "#9ca3af"

    def label_for(level):
        info = level_info.get(level)
        if info:
            return info["name"]
        return _("Level %(n)s") % {"n": level}

    def color_for(level):
        info = level_info.get(level)
        return info["color"] if info else default_color

    # Nodes : current column (depth 0, label inward/right) then residual column
    # (depth 1, label inward/left). Edge labels point into the chart so the
    # left/right margins stay symmetric with the other dashboard panels.
    # Highest severity first so the heavy, high-risk flows sit at the top of
    # each column.
    nodes = []
    for lvl in sorted(current_totals, reverse=True):
        nodes.append({
            "name": f"c{lvl}",
            "displayName": f"{label_for(lvl)} ({current_totals[lvl]})",
            "depth": 0,
            "itemStyle": {"color": color_for(lvl)},
            "label": {"position": "right"},
        })
    for lvl in sorted(residual_totals, reverse=True):
        nodes.append({
            "name": f"r{lvl}",
            "displayName": f"{label_for(lvl)} ({residual_totals[lvl]})",
            "depth": 1,
            "itemStyle": {"color": color_for(lvl)},
            "label": {"position": "left"},
        })

    links = [
        {"source": f"c{cl}", "target": f"r{rl}", "value": count}
        for (cl, rl), count in flow.items()
    ]

    return {
        "nodes": nodes,
        "links": links,
        "total": sum(flow.values()),
    }


class CreatedByMixin:
    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)






# ── Risk Dashboard ──────────────────────────────────────────


class RiskDashboardView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    """Aggregated overview of the risk module.

    Cards: total risks, risks by status, by priority, treatment decision
    distribution, current and residual heatmaps, top 10 critical risks,
    overdue treatment plans and acceptances expiring within 90 days. All
    counters are filtered by the user's allowed scopes through the
    assessment's `scopes` M2M.
    """

    template_name = "risks/dashboard.html"
    permission_required = "risks.risk.read"

    def _scope_ids(self):
        user = self.request.user
        if user.is_superuser:
            return None
        return user.get_allowed_scope_ids()

    def _scoped_risks(self):
        scope_ids = self._scope_ids()
        qs = Risk.objects.all()
        if scope_ids is not None:
            qs = qs.filter(assessment__scopes__id__in=scope_ids).distinct()
        return qs

    def _scoped_treatment_plans(self):
        scope_ids = self._scope_ids()
        qs = RiskTreatmentPlan.objects.all()
        if scope_ids is not None:
            qs = qs.filter(risk__assessment__scopes__id__in=scope_ids).distinct()
        return qs

    def _scoped_acceptances(self):
        scope_ids = self._scope_ids()
        qs = RiskAcceptance.objects.all()
        if scope_ids is not None:
            qs = qs.filter(risk__assessment__scopes__id__in=scope_ids).distinct()
        return qs

    def get_context_data(self, **kwargs):
        from datetime import timedelta as _td

        ctx = super().get_context_data(**kwargs)
        today = timezone.localdate()

        risks_qs = self._scoped_risks()
        ctx["risk_count_total"] = risks_qs.count()

        # Aggregations
        status_counts = dict(
            risks_qs.values_list("workflow_state").annotate(n=Count("pk"))
        )
        ctx["risk_status_breakdown"] = [
            {"key": key, "label": str(label), "count": status_counts.get(key, 0)}
            for key, label in RiskStatus.choices
        ]

        priority_counts = dict(
            risks_qs.values_list("priority").annotate(n=Count("pk"))
        )
        ctx["risk_priority_breakdown"] = [
            {"key": key, "label": str(label), "count": priority_counts.get(key, 0)}
            for key, label in RiskPriority.choices
        ]
        ctx["critical_high_risk_count"] = (
            priority_counts.get("critical", 0) + priority_counts.get("high", 0)
        )

        decision_counts = dict(
            risks_qs.values_list("treatment_decision").annotate(n=Count("pk"))
        )
        ctx["treatment_decision_breakdown"] = [
            {
                "key": key,
                "label": str(label),
                "count": decision_counts.get(key, 0),
            }
            for key, label in TreatmentDecision.choices
        ]

        # Current-level distribution for an at-a-glance bar
        current_level_counts = dict(
            risks_qs.exclude(current_risk_level__isnull=True)
            .values_list("current_risk_level")
            .annotate(n=Count("pk"))
        )
        ctx["current_level_counts"] = [
            {"level": lvl, "count": current_level_counts.get(lvl, 0)}
            for lvl in sorted(current_level_counts.keys())
        ]

        # Top 10 critical risks (highest current_risk_level then priority)
        priority_order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        ranked = sorted(
            risks_qs.select_related("assessment", "risk_owner"),
            key=lambda r: (
                -(r.current_risk_level or 0),
                -priority_order.get(r.priority, 0),
                r.reference or "",
            ),
        )
        ctx["top_critical_risks"] = [
            r for r in ranked
            if (r.current_risk_level is not None or r.priority in ("critical", "high"))
        ][:10]

        # Heatmaps reusing the same helpers as the global dashboard
        criteria = (
            RiskCriteria.objects.filter(is_default=True).first()
            or RiskCriteria.objects.filter(workflow_state="validated").first()
        )
        if criteria:
            ctx["matrix_criteria"] = criteria
            ctx["matrix_current"] = build_risk_matrix(
                risks_qs, criteria, "current_likelihood", "current_impact",
            )
            ctx["matrix_residual"] = build_risk_matrix(
                risks_qs, criteria, "residual_likelihood", "residual_impact",
            )
        if not ctx.get("matrix_current"):
            ctx["matrix_current"] = build_default_risk_matrix(
                risks_qs, "current_likelihood", "current_impact",
            )
        if not ctx.get("matrix_residual"):
            ctx["matrix_residual"] = build_default_risk_matrix(
                risks_qs, "residual_likelihood", "residual_impact",
            )
        ctx["current_risks_title"] = _("Current risks")
        ctx["residual_risks_title"] = _("Residual risks")

        # Overdue treatment plans
        plans_qs = self._scoped_treatment_plans()
        ctx["treatment_plan_total"] = plans_qs.count()
        terminal = {"completed", "cancelled"}
        overdue_plans = (
            plans_qs.exclude(workflow_state__in=terminal)
            .filter(
                Q(workflow_state="overdue")
                | Q(target_date__isnull=False, target_date__lt=today)
            )
            .select_related("risk", "owner")
            .order_by("target_date")
        )
        ctx["overdue_treatment_plans"] = list(overdue_plans[:10])
        ctx["overdue_treatment_plan_count"] = overdue_plans.count()

        # Acceptances expiring within 90 days
        acceptances_qs = self._scoped_acceptances()
        ctx["acceptance_total"] = acceptances_qs.filter(workflow_state="active").count()
        expiring = (
            acceptances_qs.filter(
                workflow_state="active",
                valid_until__isnull=False,
                valid_until__gte=today,
                valid_until__lte=today + _td(days=90),
            )
            .select_related("risk", "accepted_by")
            .order_by("valid_until")
        )
        ctx["expiring_acceptances"] = list(expiring[:10])
        ctx["expiring_acceptance_count"] = expiring.count()

        return ctx


# ── Risk Assessment ─────────────────────────────────────────

# Default 4-state lifecycle options, used for facets on models whose status
# facet maps to the generic ``workflow_state`` (no domain status field).
DEFAULT_WORKFLOW_STATUS_OPTIONS = [
    ("draft", _l("Draft")),
    ("pending", _l("Pending validation")),
    ("validated", _l("Validated")),
    ("archived", _l("Archived")),
]

ASSESSMENT_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": AssessmentStatus.choices},
]
ASSESSMENT_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Name")},
]
ASSESSMENT_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "scopes", "label": _l("Scopes")},
    {"key": "assessor", "label": _l("Assessor")},
    {"key": "date", "label": _l("Date")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class RiskAssessmentListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin,
    SortableListMixin, ListView
):
    model = RiskAssessment
    template_name = "risks/assessment_list.html"
    status_field = "workflow_state"
    context_object_name = "assessments"
    permission_required = "risks.assessment.read"
    filter_groups = ASSESSMENT_FILTER_GROUPS
    text_filters = ASSESSMENT_TEXT_FILTERS
    columns = ASSESSMENT_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "methodology": "methodology",
        "date": "assessment_date",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes").select_related("assessor", "risk_criteria")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class RiskAssessmentDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    model = RiskAssessment
    template_name = "risks/assessment_detail.html"
    context_object_name = "assessment"
    permission_required = "risks.assessment.read"
    edit_url_name = "risks:assessment-update"
    edit_permission = "risks.assessment.update"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        assessment_risks = self.object.risks.all()
        ctx["risks"] = assessment_risks[:20]
        ctx["iso27005_risks"] = self.object.iso27005_risks.select_related(
            "threat", "vulnerability", "risk"
        ).all()[:50]

        # Catalog counts for methodology workflow steps
        ctx["threat_count"] = Threat.objects.count()
        ctx["vulnerability_count"] = Vulnerability.objects.count()

        # EBIOS RM workshop progress (only meaningful for ebios_rm assessments)
        if self.object.methodology == Methodology.EBIOS_RM:
            ctx.update(build_ebios_stepper_context(self.object))

        # Risk matrices for this assessment
        criteria = self.object.risk_criteria
        if criteria:
            ctx["matrix_criteria"] = criteria
            ctx["matrix_current"] = build_risk_matrix(
                assessment_risks, criteria, "current_likelihood", "current_impact"
            )
            ctx["matrix_residual"] = build_risk_matrix(
                assessment_risks, criteria, "residual_likelihood", "residual_impact"
            )
        return ctx


class RiskAssessmentCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = RiskAssessment
    form_class = RiskAssessmentCreateForm
    template_name = "risks/assessment_form.html"
    modal_template_name = "risks/assessment_form_modal.html"
    permission_required = "risks.assessment.create"
    modal_title_create = _l("New risk assessment")
    modal_title_update = _l("Edit risk assessment")
    success_url = reverse_lazy("risks:assessment-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class RiskAssessmentUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = RiskAssessment
    form_class = RiskAssessmentUpdateForm
    template_name = "risks/assessment_form.html"
    modal_template_name = "risks/assessment_form_modal.html"
    permission_required = "risks.assessment.update"
    modal_title_create = _l("New risk assessment")
    modal_title_update = _l("Edit risk assessment")
    success_url = reverse_lazy("risks:assessment-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class RiskAssessmentDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = RiskAssessment
    template_name = "risks/confirm_delete.html"
    permission_required = "risks.assessment.delete"
    success_url = reverse_lazy("risks:assessment-list")


class RiskAssessmentTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    ScopeFilterMixin, SortableListMixin, ListView
):
    model = RiskAssessment
    permission_required = "risks.assessment.read"
    template_name = "risks/assessment_table_body.html"
    context_object_name = "assessments"
    paginate_by = 50
    sortable_fields = RiskAssessmentListView.sortable_fields
    default_sort = RiskAssessmentListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = ASSESSMENT_FILTER_GROUPS
    text_filters = ASSESSMENT_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes").select_related("assessor", "risk_criteria")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class ISO27005ReportExportView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, View):
    """Generate and return an ISO 27005 risk assessment DOCX report.

    The export is filtered by the user's allowed scopes via the assessment's
    `scopes` M2M; the generated file is persisted as a `Report` for
    discoverability through the reports list.
    """

    scope_parent_lookup = "scopes"
    permission_required = "risks.export.read"

    def get_queryset(self):
        return RiskAssessment.objects.all()

    def get(self, request, pk, *args, **kwargs):
        assessment = get_scoped_object_or_404(request.user, self.get_queryset(), pk=pk)
        # Re-apply scope filter using the same mixin contract.
        user = request.user
        if not user.is_superuser:
            scope_ids = user.get_allowed_scope_ids()
            if scope_ids is not None:
                if not assessment.scopes.filter(id__in=scope_ids).exists():
                    from django.http import HttpResponseForbidden
                    return HttpResponseForbidden(
                        _("Assessment is outside your allowed scopes.")
                    )

        from reports.constants import ReportStatus, ReportType
        from reports.iso27005_report import generate_iso27005_report_docx
        from reports.models import Report

        try:
            filename, content = generate_iso27005_report_docx(assessment, user)
        except Exception:
            Report.objects.record(
                user, sources=[assessment],
                report_type=ReportType.ISO27005_REPORT,
                name=f"ISO 27005 report - {assessment.reference}",
                status=ReportStatus.FAILED,
            )
            raise

        Report.objects.record(
            user, sources=[assessment],
            report_type=ReportType.ISO27005_REPORT,
            name=f"ISO 27005 report - {assessment.reference} - "
                 f"{timezone.now().strftime('%Y-%m-%d %H:%M')}",
            status=ReportStatus.COMPLETED,
            file_content=content,
            file_name=filename,
        )

        response = HttpResponse(
            content,
            content_type=(
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            ),
        )
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


# ── Risk Criteria ───────────────────────────────────────────

CRITERIA_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": DEFAULT_WORKFLOW_STATUS_OPTIONS},
]
CRITERIA_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Name")},
]
CRITERIA_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "scopes", "label": _l("Scopes")},
    {"key": "threshold", "label": _l("Acceptance threshold")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class RiskCriteriaListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin,
    SortableListMixin, ListView
):
    model = RiskCriteria
    template_name = "risks/criteria_list.html"
    context_object_name = "criteria_list"
    permission_required = "risks.criteria.read"
    filter_groups = CRITERIA_FILTER_GROUPS
    text_filters = CRITERIA_TEXT_FILTERS
    columns = CRITERIA_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class RiskCriteriaDetailView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin, DetailView):
    model = RiskCriteria
    template_name = "risks/criteria_detail.html"
    context_object_name = "criteria"
    permission_required = "risks.criteria.read"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["scale_levels"] = self.object.scale_levels.all()
        ctx["risk_levels"] = self.object.risk_levels.all()
        return ctx


class CriteriaFormsetMixin:
    """Shared formset handling for RiskCriteria create / update views."""

    def _build_formsets(self, instance=None, data=None):
        kwargs_l = {"instance": instance, "prefix": "likelihood"}
        kwargs_i = {"instance": instance, "prefix": "impact"}
        kwargs_r = {"instance": instance, "prefix": "risklevel"}
        if instance and instance.pk:
            kwargs_l["queryset"] = instance.scale_levels.filter(
                scale_type="likelihood"
            ).order_by("level")
            kwargs_i["queryset"] = instance.scale_levels.filter(
                scale_type="impact"
            ).order_by("level")
        if data is not None:
            kwargs_l["data"] = data
            kwargs_i["data"] = data
            kwargs_r["data"] = data
        return (
            LikelihoodFormSet(**kwargs_l),
            ImpactFormSet(**kwargs_i),
            RiskLevelFormSet(**kwargs_r),
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if "likelihood_fs" not in ctx:
            lfs, ifs, rfs = self._build_formsets(
                instance=getattr(self, "object", None)
            )
            ctx["likelihood_fs"] = lfs
            ctx["impact_fs"] = ifs
            ctx["risklevel_fs"] = rfs
        return ctx

    def _save_formsets(self, instance, likelihood_fs, impact_fs, risklevel_fs):
        for obj in likelihood_fs.save(commit=False):
            obj.scale_type = "likelihood"
            obj.save()
        for obj in likelihood_fs.deleted_objects:
            obj.delete()
        for obj in impact_fs.save(commit=False):
            obj.scale_type = "impact"
            obj.save()
        for obj in impact_fs.deleted_objects:
            obj.delete()
        risklevel_fs.save()
        # Recompute the risk matrix from the updated scales
        instance.rebuild_risk_matrix()


class RiskCriteriaCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreatedByMixin, CriteriaFormsetMixin, CreateView):
    model = RiskCriteria
    form_class = RiskCriteriaForm
    template_name = "risks/criteria_form.html"
    permission_required = "risks.criteria.create"
    success_url = reverse_lazy("risks:criteria-list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def post(self, request, *args, **kwargs):
        self.object = None
        form = self.get_form()
        lfs, ifs, rfs = self._build_formsets(data=request.POST)
        if form.is_valid() and lfs.is_valid() and ifs.is_valid() and rfs.is_valid():
            self.object = form.save()
            lfs.instance = self.object
            ifs.instance = self.object
            rfs.instance = self.object
            self._save_formsets(self.object, lfs, ifs, rfs)
            return redirect(self.success_url)
        ctx = self.get_context_data(
            form=form, likelihood_fs=lfs, impact_fs=ifs, risklevel_fs=rfs,
        )
        return self.render_to_response(ctx)


class RiskCriteriaUpdateView(LoginRequiredMixin, PermissionRequiredMixin, CriteriaFormsetMixin, ScopeFilterMixin, UpdateView):
    model = RiskCriteria
    form_class = RiskCriteriaForm
    template_name = "risks/criteria_form.html"
    permission_required = "risks.criteria.update"
    success_url = reverse_lazy("risks:criteria-list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        form = self.get_form()
        lfs, ifs, rfs = self._build_formsets(
            instance=self.object, data=request.POST,
        )
        if form.is_valid() and lfs.is_valid() and ifs.is_valid() and rfs.is_valid():
            self.object = form.save()
            self._save_formsets(self.object, lfs, ifs, rfs)
            return redirect(self.success_url)
        ctx = self.get_context_data(
            form=form, likelihood_fs=lfs, impact_fs=ifs, risklevel_fs=rfs,
        )
        return self.render_to_response(ctx)


class RiskCriteriaDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = RiskCriteria
    template_name = "risks/confirm_delete.html"
    permission_required = "risks.criteria.delete"
    success_url = reverse_lazy("risks:criteria-list")


class RiskCriteriaTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    ScopeFilterMixin, SortableListMixin, ListView
):
    model = RiskCriteria
    permission_required = "risks.criteria.read"
    template_name = "risks/criteria_table_body.html"
    context_object_name = "criteria_list"
    paginate_by = 50
    sortable_fields = RiskCriteriaListView.sortable_fields
    default_sort = RiskCriteriaListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = CRITERIA_FILTER_GROUPS
    text_filters = CRITERIA_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


# ── Risk ────────────────────────────────────────────────────

RISK_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": RiskStatus.choices},
    {"param": "priority", "field": "priority", "label": _l("Priority"), "options": RiskPriority.choices},
    {"param": "treatment_decision", "field": "treatment_decision", "label": _l("Treatment decision"), "options": TreatmentDecision.choices},
]
RISK_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Name")},
]
RISK_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "priority", "label": _l("Priority")},
    {"key": "status", "label": _l("Status")},
    {"key": "owner", "label": _l("Owner")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class RiskListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin,
    SortableListMixin, ListView
):
    scope_parent_lookup = "assessment__scopes"
    model = Risk
    template_name = "risks/risk_list.html"
    status_field = "workflow_state"
    context_object_name = "risks"
    permission_required = "risks.risk.read"
    filter_groups = RISK_FILTER_GROUPS
    text_filters = RISK_TEXT_FILTERS
    columns = RISK_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "priority": "priority",
        "current_level": "current_risk_level",
        "treatment": "treatment_decision",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name"]

    def get_queryset(self):
        qs = super().get_queryset().select_related("assessment", "risk_owner")
        params = self.request.GET

        assessment_id = parse_uuid(params.get("assessment"))
        if assessment_id:
            qs = qs.filter(assessment_id=assessment_id)

        date_after = parse_date_param(params.get("date_after"))
        if date_after:
            qs = qs.filter(created_at__date__gte=date_after)
        date_before = parse_date_param(params.get("date_before"))
        if date_before:
            qs = qs.filter(created_at__date__lte=date_before)

        m2m_filters = {
            "essential_asset": "affected_essential_assets__id",
            "support_asset": "affected_support_assets__id",
            "threat": "iso27005_sources__threat_id",
            "vulnerability": "iso27005_sources__vulnerability_id",
            "linked_requirement": "linked_requirements__id",
        }
        for param, lookup in m2m_filters.items():
            value = parse_uuid(params.get(param))
            if value:
                qs = qs.filter(**{lookup: value})

        qs = self.filter_queryset_predefined(qs)
        qs = self.filter_queryset_advanced(qs)
        # M2M joins can produce duplicate rows; deduplicate.
        return qs.distinct()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET

        # Choices for the advanced filter dropdowns. Limited to entities
        # actually referenced by the user's accessible risks to keep the
        # selects manageable.
        from assets.models import EssentialAsset, SupportAsset
        from compliance.models import Requirement
        from risks.models import Threat, Vulnerability

        base_qs = super().get_queryset()
        risk_ids = list(base_qs.values_list("pk", flat=True))

        if risk_ids:
            ctx["essential_asset_choices"] = (
                EssentialAsset.objects.filter(risks__in=risk_ids)
                .distinct()
                .order_by("name")
            )
            ctx["support_asset_choices"] = (
                SupportAsset.objects.filter(risks__in=risk_ids)
                .distinct()
                .order_by("name")
            )
            ctx["threat_choices"] = (
                Threat.objects.filter(iso27005_risks__risk_id__in=risk_ids)
                .distinct()
                .order_by("name")
            )
            ctx["vulnerability_choices"] = (
                Vulnerability.objects.filter(iso27005_risks__risk_id__in=risk_ids)
                .distinct()
                .order_by("name")
            )
            ctx["requirement_choices"] = (
                Requirement.objects.filter(linked_risks__in=risk_ids)
                .select_related("framework")
                .distinct()
                .order_by("requirement_number", "reference")
            )
        else:
            ctx["essential_asset_choices"] = []
            ctx["support_asset_choices"] = []
            ctx["threat_choices"] = []
            ctx["vulnerability_choices"] = []
            ctx["requirement_choices"] = []

        ctx["treatment_decision_choices"] = TreatmentDecision.choices
        ctx["has_advanced_filter"] = any(
            params.get(key)
            for key in (
                "treatment_decision", "date_after", "date_before",
                "essential_asset", "support_asset", "threat",
                "vulnerability", "linked_requirement",
            )
        )
        return ctx


class RiskBulkActionView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Run a bulk action (delete) on a list of risk UUIDs.

    Only operates on risks the user can see (scope-filtered). The action
    must be ``delete``. The destination URL after the action is the risk
    list; selected_ids are read from the form's `risk_ids` field (multiple).
    """

    permission_required = "risks.risk.read"
    SUPPORTED_ACTIONS = {"delete"}

    def post(self, request, *args, **kwargs):
        action = request.POST.get("action", "")
        # Coerce to valid UUIDs up front: a malformed id would otherwise raise
        # ValidationError when the pk__in filter is evaluated (HTTP 500).
        ids = [pk for pk in (parse_uuid(i) for i in request.POST.getlist("risk_ids")) if pk]
        if action not in self.SUPPORTED_ACTIONS:
            messages.error(request, _("Unsupported bulk action."))
            return redirect("risks:risk-list")
        if not ids:
            messages.warning(request, _("No risks selected."))
            return redirect("risks:risk-list")

        qs = Risk.objects.filter(pk__in=ids)
        user = request.user
        if not user.is_superuser:
            scope_ids = user.get_allowed_scope_ids()
            if scope_ids is not None:
                qs = qs.filter(assessment__scopes__id__in=scope_ids).distinct()

        if not user.is_superuser and not user.has_perm("risks.risk.delete"):
            messages.error(request, _("You do not have permission to delete risks."))
            return redirect("risks:risk-list")
        count, _details = qs.delete()
        messages.success(
            request,
            _("%(count)d risk(s) deleted.") % {"count": count},
        )
        return redirect("risks:risk-list")


def _risk_named_in(request):
    """The risk a creation was opened from (``?risk=<id>``), within reach, or ``None``."""
    return get_scoped_object_or_none(request.user, Risk, pk=parse_uuid(request.GET.get("risk")))


class _OpenedFromARisk:
    """A creation that may be opened from the page of a risk (``?risk=<id>``).

    That risk is then the answer of the form, when the user may reach it :
    the form does not ask for it.
    """

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        risk = _risk_named_in(self.request)
        if risk is not None:
            initial["risk"] = risk.pk
        return initial


def _assessment_named_in(request):
    """The assessment a creation was opened from (``?assessment=<id>``), within reach.

    ``None`` when the address names none, something that is not an
    identifier, or an assessment out of the user's scopes : the three read the
    same, and none raises.
    """
    return get_scoped_object_or_none(
        request.user, RiskAssessment, pk=parse_uuid(request.GET.get("assessment")),
    )


class RiskDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    scope_parent_lookup = "assessment__scopes"
    model = Risk
    template_name = "risks/risk_detail.html"
    context_object_name = "risk"
    permission_required = "risks.risk.read"
    edit_url_name = "risks:risk-update"
    edit_permission = "risks.risk.update"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["treatment_plans"] = self.object.treatment_plans.all()
        ctx["acceptances"] = self.object.acceptances.all()
        ctx["iso27005_sources"] = self.object.iso27005_sources.select_related("threat", "vulnerability").all()
        # RG-CTL-20 : the controls and their effectiveness justify the
        # residual level the assessor sets.
        ctx["linked_controls"] = linked_controls(self.object, self.request.user)
        ctx["risk_grid"] = build_risk_grid(self.object)
        return ctx


class RiskCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Risk
    form_class = RiskCreateForm
    template_name = "risks/risk_form.html"
    modal_template_name = "risks/risk_form_modal.html"
    permission_required = "risks.risk.create"
    modal_title_create = _l("New risk")
    modal_title_update = _l("Edit risk")
    success_url = reverse_lazy("risks:risk-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def dispatch(self, request, *args, **kwargs):
        # A risk is opened from an assessment : without one the reader may
        # reach (none named, a malformed one, one out of their scopes), they
        # are sent to the assessments.
        if request.user.is_authenticated and _assessment_named_in(request) is None:
            messages.info(
                request,
                _("Please select an assessment and use its methodology workflow to create risks."),
            )
            return redirect("risks:assessment-list")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        initial["assessment"] = _assessment_named_in(self.request).pk
        return initial


class RiskUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HtmxFormMixin, UpdateView):
    scope_parent_lookup = "assessment__scopes"
    model = Risk
    form_class = RiskUpdateForm
    template_name = "risks/risk_form.html"
    modal_template_name = "risks/risk_form_modal.html"
    permission_required = "risks.risk.update"
    modal_title_create = _l("New risk")
    modal_title_update = _l("Edit risk")
    success_url = reverse_lazy("risks:risk-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class RiskDeleteView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, DeleteView):
    scope_parent_lookup = "assessment__scopes"
    model = Risk
    template_name = "risks/confirm_delete.html"
    permission_required = "risks.risk.delete"
    success_url = reverse_lazy("risks:risk-list")


class RiskTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    ScopeFilterMixin, SortableListMixin, ListView
):
    scope_parent_lookup = "assessment__scopes"
    model = Risk
    permission_required = "risks.risk.read"
    template_name = "risks/risk_table_body.html"
    context_object_name = "risks"
    paginate_by = 50
    sortable_fields = RiskListView.sortable_fields
    default_sort = RiskListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = RISK_FILTER_GROUPS
    text_filters = RISK_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().select_related("assessment", "risk_owner")
        params = self.request.GET

        assessment_id = parse_uuid(params.get("assessment"))
        if assessment_id:
            qs = qs.filter(assessment_id=assessment_id)

        date_after = parse_date_param(params.get("date_after"))
        if date_after:
            qs = qs.filter(created_at__date__gte=date_after)
        date_before = parse_date_param(params.get("date_before"))
        if date_before:
            qs = qs.filter(created_at__date__lte=date_before)

        m2m_filters = {
            "essential_asset": "affected_essential_assets__id",
            "support_asset": "affected_support_assets__id",
            "threat": "iso27005_sources__threat_id",
            "vulnerability": "iso27005_sources__vulnerability_id",
            "linked_requirement": "linked_requirements__id",
        }
        for param, lookup in m2m_filters.items():
            value = parse_uuid(params.get(param))
            if value:
                qs = qs.filter(**{lookup: value})

        qs = self.filter_queryset_predefined(qs)
        qs = self.filter_queryset_advanced(qs)
        return qs.distinct()


class RiskRegisterExportView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Generate and return an Excel export of the risk register.

    Applies the same scope filtering as RiskListView; honours the same
    optional `assessment`, `status` and `priority` query parameters so that
    the export matches what the user sees in the UI. The generated file is
    also persisted as a `Report` for traceability.
    """

    permission_required = "risks.export.read"

    def get(self, request, *args, **kwargs):
        qs = Risk.objects.all()
        user = request.user
        if not user.is_superuser:
            scope_ids = user.get_allowed_scope_ids()
            if scope_ids is not None:
                qs = qs.filter(assessment__scopes__id__in=scope_ids).distinct()

        assessment_id = parse_uuid(request.GET.get("assessment"))
        if assessment_id:
            qs = qs.filter(assessment_id=assessment_id)
        status_filter = request.GET.get("status")
        if status_filter:
            qs = qs.filter(workflow_state=status_filter)
        priority = request.GET.get("priority")
        if priority:
            qs = qs.filter(priority=priority)

        from reports.constants import ReportStatus, ReportType
        from reports.generators import generate_risk_register_xlsx
        from reports.models import Report
        from reports.models.report import scopes_of_risks

        try:
            filename, content = generate_risk_register_xlsx(qs, user)
        except Exception:
            Report.objects.record(
                user, scope_ids=scopes_of_risks(qs),
                report_type=ReportType.RISK_REGISTER,
                name="Risk register",
                status=ReportStatus.FAILED,
            )
            raise

        Report.objects.record(
            user, scope_ids=scopes_of_risks(qs),
            report_type=ReportType.RISK_REGISTER,
            name=f"Risk register - {timezone.now().strftime('%Y-%m-%d %H:%M')}",
            status=ReportStatus.COMPLETED,
            file_content=content,
            file_name=filename,
        )

        response = HttpResponse(
            content,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


# ── Treatment Plan ──────────────────────────────────────────

TREATMENT_PLAN_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": TreatmentPlanStatus.choices},
]
TREATMENT_PLAN_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Name")},
]
TREATMENT_PLAN_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "owner", "label": _l("Owner")},
    {"key": "progress", "label": _l("Progress")},
    {"key": "target_date", "label": _l("Target date")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class TreatmentPlanListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin,
    SortableListMixin, ListView
):
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskTreatmentPlan
    template_name = "risks/treatment_plan_list.html"
    status_field = "workflow_state"
    context_object_name = "plans"
    permission_required = "risks.treatment.read"
    filter_groups = TREATMENT_PLAN_FILTER_GROUPS
    text_filters = TREATMENT_PLAN_TEXT_FILTERS
    columns = TREATMENT_PLAN_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "type": "treatment_type",
        "target_date": "target_date",
        "progress": "progress_percentage",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "name", "risk__reference"]

    def get_queryset(self):
        qs = super().get_queryset().select_related("risk", "owner")
        assessment_id = parse_uuid(self.request.GET.get("assessment"))
        if assessment_id:
            qs = qs.filter(risk__assessment_id=assessment_id)
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class TreatmentPlanDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "risks:treatment-plan-update"
    edit_permission = "risks.treatment.update"
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskTreatmentPlan
    template_name = "risks/treatment_plan_detail.html"
    context_object_name = "plan"
    permission_required = "risks.treatment.read"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["actions"] = self.object.actions.select_related("owner").all()
        ctx["related_action_plans"] = self.object.related_action_plans.select_related(
            "owner"
        ).all()
        ctx["linked_controls"] = linked_controls(self.object, self.request.user)
        return ctx


class TreatmentPlanCreateView(LoginRequiredMixin, PermissionRequiredMixin, _OpenedFromARisk, HtmxFormMixin, CreatedByMixin, CreateView):
    model = RiskTreatmentPlan
    form_class = RiskTreatmentPlanCreateForm
    template_name = "risks/treatment_plan_form.html"
    modal_template_name = "risks/treatment_plan_form_modal.html"
    permission_required = "risks.treatment.create"
    modal_title_create = _l("New treatment plan")
    modal_title_update = _l("Edit treatment plan")
    success_url = reverse_lazy("risks:treatment-plan-list")
    land_on_record = True


class TreatmentPlanUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HtmxFormMixin, UpdateView):
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskTreatmentPlan
    form_class = RiskTreatmentPlanUpdateForm
    template_name = "risks/treatment_plan_form.html"
    modal_template_name = "risks/treatment_plan_form_modal.html"
    permission_required = "risks.treatment.update"
    modal_title_create = _l("New treatment plan")
    modal_title_update = _l("Edit treatment plan")
    success_url = reverse_lazy("risks:treatment-plan-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class TreatmentPlanDeleteView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, DeleteView):
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskTreatmentPlan
    template_name = "risks/confirm_delete.html"
    permission_required = "risks.treatment.delete"
    success_url = reverse_lazy("risks:treatment-plan-list")


class TreatmentPlanTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    ScopeFilterMixin, SortableListMixin, ListView
):
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskTreatmentPlan
    permission_required = "risks.treatment.read"
    template_name = "risks/treatment_plan_table_body.html"
    context_object_name = "plans"
    paginate_by = 50
    sortable_fields = TreatmentPlanListView.sortable_fields
    default_sort = TreatmentPlanListView.default_sort
    search_fields = ["reference", "name", "risk__reference"]
    filter_groups = TREATMENT_PLAN_FILTER_GROUPS
    text_filters = TREATMENT_PLAN_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().select_related("risk", "owner")
        assessment_id = parse_uuid(self.request.GET.get("assessment"))
        if assessment_id:
            qs = qs.filter(risk__assessment_id=assessment_id)
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


# ── Treatment Action (inline editing under a plan) ──────────


class TreatmentActionCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = TreatmentAction
    form_class = TreatmentActionCreateForm
    template_name = "risks/treatment_action_form.html"
    modal_template_name = "risks/treatment_action_form_modal.html"
    permission_required = "risks.treatment.update"
    modal_title_create = _l("New treatment action")
    modal_title_update = _l("Edit treatment action")

    def get_initial(self):
        initial = super().get_initial()
        plan_id = self.kwargs.get("plan_pk") or self.request.GET.get("treatment_plan")
        if plan_id:
            initial["treatment_plan"] = plan_id
        return initial

    def get_success_url(self):
        if self.object and self.object.treatment_plan_id:
            return reverse_lazy(
                "risks:treatment-plan-detail",
                kwargs={"pk": self.object.treatment_plan_id},
            )
        return reverse_lazy("risks:treatment-plan-list")


class TreatmentActionUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, UpdateView):
    model = TreatmentAction
    form_class = TreatmentActionUpdateForm
    template_name = "risks/treatment_action_form.html"
    modal_template_name = "risks/treatment_action_form_modal.html"
    permission_required = "risks.treatment.update"
    modal_title_create = _l("New treatment action")
    modal_title_update = _l("Edit treatment action")

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        scope_ids = user.get_allowed_scope_ids()
        if scope_ids is None:
            return qs
        return qs.filter(
            treatment_plan__risk__assessment__scopes__id__in=scope_ids,
        ).distinct()

    def get_success_url(self):
        if self.object and self.object.treatment_plan_id:
            return reverse_lazy(
                "risks:treatment-plan-detail",
                kwargs={"pk": self.object.treatment_plan_id},
            )
        return reverse_lazy("risks:treatment-plan-list")


class TreatmentActionDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = TreatmentAction
    template_name = "risks/confirm_delete.html"
    permission_required = "risks.treatment.update"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        scope_ids = user.get_allowed_scope_ids()
        if scope_ids is None:
            return qs
        return qs.filter(
            treatment_plan__risk__assessment__scopes__id__in=scope_ids,
        ).distinct()

    def get_success_url(self):
        plan_id = self.object.treatment_plan_id if self.object else None
        if plan_id:
            return reverse_lazy(
                "risks:treatment-plan-detail", kwargs={"pk": plan_id},
            )
        return reverse_lazy("risks:treatment-plan-list")


# ── Risk Acceptance ─────────────────────────────────────────

ACCEPTANCE_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": AcceptanceStatus.choices},
]
ACCEPTANCE_TEXT_FILTERS = [
    {"param": "justification", "field": "justification", "label": _l("Justification")},
]
ACCEPTANCE_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "risk", "label": _l("Risk"), "always": True},
    {"key": "accepted_by", "label": _l("Accepted by")},
    {"key": "level", "label": _l("Level at acceptance")},
    {"key": "valid_until", "label": _l("Valid until")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class RiskAcceptanceListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin,
    SortableListMixin, ListView
):
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskAcceptance
    template_name = "risks/acceptance_list.html"
    status_field = "workflow_state"
    context_object_name = "acceptances"
    permission_required = "risks.acceptance.read"
    filter_groups = ACCEPTANCE_FILTER_GROUPS
    text_filters = ACCEPTANCE_TEXT_FILTERS
    columns = ACCEPTANCE_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "risk": "risk__reference",
        "valid_until": "valid_until",
        "workflow_state": "workflow_state",
    }
    default_sort = "reference"
    search_fields = ["reference", "risk__reference", "risk__name"]

    def get_queryset(self):
        qs = super().get_queryset().select_related("risk", "accepted_by")
        assessment_id = parse_uuid(self.request.GET.get("assessment"))
        if assessment_id:
            qs = qs.filter(risk__assessment_id=assessment_id)
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class RiskAcceptanceDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    edit_url_name = "risks:acceptance-update"
    edit_permission = "risks.acceptance.update"
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskAcceptance
    template_name = "risks/acceptance_detail.html"
    context_object_name = "acceptance"
    permission_required = "risks.acceptance.read"


class RiskAcceptanceCreateView(LoginRequiredMixin, PermissionRequiredMixin, _OpenedFromARisk, HtmxFormMixin, CreatedByMixin, CreateView):
    model = RiskAcceptance
    form_class = RiskAcceptanceCreateForm
    template_name = "risks/acceptance_form.html"
    modal_template_name = "risks/acceptance_form_modal.html"
    permission_required = "risks.acceptance.create"
    modal_title_create = _l("New risk acceptance")
    modal_title_update = _l("Edit risk acceptance")
    success_url = reverse_lazy("risks:acceptance-list")
    land_on_record = True


class RiskAcceptanceUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HtmxFormMixin, UpdateView):
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskAcceptance
    form_class = RiskAcceptanceUpdateForm
    template_name = "risks/acceptance_form.html"
    modal_template_name = "risks/acceptance_form_modal.html"
    permission_required = "risks.acceptance.update"
    modal_title_create = _l("New risk acceptance")
    modal_title_update = _l("Edit risk acceptance")
    success_url = reverse_lazy("risks:acceptance-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class RiskAcceptanceDeleteView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, DeleteView):
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskAcceptance
    template_name = "risks/confirm_delete.html"
    permission_required = "risks.acceptance.delete"
    success_url = reverse_lazy("risks:acceptance-list")


class RiskAcceptanceTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    ScopeFilterMixin, SortableListMixin, ListView
):
    scope_parent_lookup = "risk__assessment__scopes"
    model = RiskAcceptance
    permission_required = "risks.acceptance.read"
    template_name = "risks/acceptance_table_body.html"
    context_object_name = "acceptances"
    paginate_by = 50
    sortable_fields = RiskAcceptanceListView.sortable_fields
    default_sort = RiskAcceptanceListView.default_sort
    search_fields = ["reference", "risk__reference", "risk__name"]
    filter_groups = ACCEPTANCE_FILTER_GROUPS
    text_filters = ACCEPTANCE_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().select_related("risk", "accepted_by")
        assessment_id = parse_uuid(self.request.GET.get("assessment"))
        if assessment_id:
            qs = qs.filter(risk__assessment_id=assessment_id)
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


# ── Threat ──────────────────────────────────────────────────

THREAT_FILTER_GROUPS = [
    {"param": "type", "field": "type", "label": _l("Type"), "options": ThreatType.choices},
    {"param": "status", "field": "status", "label": _l("Status"), "options": ThreatStatus.choices},
]
THREAT_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Name")},
]
THREAT_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "type", "label": _l("Type")},
    {"key": "scopes", "label": _l("Scopes")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class ThreatListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin,
    SortableListMixin, ListView
):
    model = Threat
    template_name = "risks/threat_list.html"
    status_field = "status"
    context_object_name = "threats"
    permission_required = "risks.threat.read"
    filter_groups = THREAT_FILTER_GROUPS
    text_filters = THREAT_TEXT_FILTERS
    columns = THREAT_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "type": "type",
        "origin": "origin",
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
        # When opened via "Manage" from a risk assessment workflow, keep a
        # back link so the user does not lose the assessment context.
        assessment_id = parse_uuid(self.request.GET.get("assessment"))
        ctx["parent_assessment"] = None
        if assessment_id:
            ctx["parent_assessment"] = get_scoped_object_or_none(
                self.request.user, RiskAssessment, pk=assessment_id,
            )
        return ctx


class ThreatDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    model = Threat
    template_name = "risks/threat_detail.html"
    context_object_name = "threat"
    permission_required = "risks.threat.read"
    edit_url_name = "risks:threat-update"
    edit_permission = "risks.threat.update"


class ThreatCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Threat
    form_class = ThreatCreateForm
    template_name = "risks/threat_form.html"
    modal_template_name = "risks/threat_form_modal.html"
    permission_required = "risks.threat.create"
    modal_title_create = _l("New threat")
    modal_title_update = _l("Edit threat")
    success_url = reverse_lazy("risks:threat-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ThreatUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = Threat
    form_class = ThreatUpdateForm
    template_name = "risks/threat_form.html"
    modal_template_name = "risks/threat_form_modal.html"
    permission_required = "risks.threat.update"
    modal_title_create = _l("New threat")
    modal_title_update = _l("Edit threat")
    success_url = reverse_lazy("risks:threat-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ThreatDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Threat
    template_name = "risks/confirm_delete.html"
    permission_required = "risks.threat.delete"
    success_url = reverse_lazy("risks:threat-list")


class ThreatTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    ScopeFilterMixin, SortableListMixin, ListView
):
    model = Threat
    permission_required = "risks.threat.read"
    template_name = "risks/threat_table_body.html"
    context_object_name = "threats"
    paginate_by = 50
    sortable_fields = ThreatListView.sortable_fields
    default_sort = ThreatListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = THREAT_FILTER_GROUPS
    text_filters = THREAT_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


# ── Vulnerability ───────────────────────────────────────────

VULNERABILITY_FILTER_GROUPS = [
    {"param": "category", "field": "category", "label": _l("Category"), "options": VulnerabilityCategory.choices},
    {"param": "severity", "field": "severity", "label": _l("Severity"), "options": Severity.choices},
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": VulnerabilityStatus.choices},
]
VULNERABILITY_TEXT_FILTERS = [
    {"param": "name", "field": "name", "label": _l("Name")},
]
VULNERABILITY_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "severity", "label": _l("Severity")},
    {"key": "scopes", "label": _l("Scopes")},
    {"key": "status", "label": _l("Status")},
    {"key": "tags", "label": _l("Tags")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class VulnerabilityListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin,
    SortableListMixin, ListView
):
    model = Vulnerability
    template_name = "risks/vulnerability_list.html"
    status_field = "workflow_state"
    context_object_name = "vulnerabilities"
    permission_required = "risks.vulnerability.read"
    filter_groups = VULNERABILITY_FILTER_GROUPS
    text_filters = VULNERABILITY_TEXT_FILTERS
    columns = VULNERABILITY_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "name": "name",
        "category": "category",
        "severity": "severity",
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
        assessment_id = parse_uuid(self.request.GET.get("assessment"))
        ctx["parent_assessment"] = None
        if assessment_id:
            ctx["parent_assessment"] = get_scoped_object_or_none(
                self.request.user, RiskAssessment, pk=assessment_id,
            )
        return ctx


class VulnerabilityDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    model = Vulnerability
    template_name = "risks/vulnerability_detail.html"
    context_object_name = "vulnerability"
    permission_required = "risks.vulnerability.read"
    edit_url_name = "risks:vulnerability-update"
    edit_permission = "risks.vulnerability.update"


class VulnerabilityCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = Vulnerability
    form_class = VulnerabilityCreateForm
    template_name = "risks/vulnerability_form.html"
    modal_template_name = "risks/vulnerability_form_modal.html"
    permission_required = "risks.vulnerability.create"
    modal_title_create = _l("New vulnerability")
    modal_title_update = _l("Edit vulnerability")
    success_url = reverse_lazy("risks:vulnerability-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class VulnerabilityUpdateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, ScopeFilterMixin, UpdateView):
    model = Vulnerability
    form_class = VulnerabilityUpdateForm
    template_name = "risks/vulnerability_form.html"
    modal_template_name = "risks/vulnerability_form_modal.html"
    permission_required = "risks.vulnerability.update"
    modal_title_create = _l("New vulnerability")
    modal_title_update = _l("Edit vulnerability")
    success_url = reverse_lazy("risks:vulnerability-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class VulnerabilityDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Vulnerability
    template_name = "risks/confirm_delete.html"
    permission_required = "risks.vulnerability.delete"
    success_url = reverse_lazy("risks:vulnerability-list")


class VulnerabilityTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    ScopeFilterMixin, SortableListMixin, ListView
):
    model = Vulnerability
    permission_required = "risks.vulnerability.read"
    template_name = "risks/vulnerability_table_body.html"
    context_object_name = "vulnerabilities"
    paginate_by = 50
    sortable_fields = VulnerabilityListView.sortable_fields
    default_sort = VulnerabilityListView.default_sort
    search_fields = ["reference", "name"]
    filter_groups = VULNERABILITY_FILTER_GROUPS
    text_filters = VULNERABILITY_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().prefetch_related("scopes")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


# ── Scale choices API (AJAX) ────────────────────────────────

@login_required
def scale_choices_api(request):
    """Return scale choices JSON for a given assessment's criteria."""
    from .forms import get_scale_choices

    assessment_id = parse_uuid(request.GET.get("assessment"))
    criteria = None
    if assessment_id:
        # Only an assessment the user may see: anything else answers with the
        # default scales, as for an unknown id.
        qs = RiskAssessment.objects.select_related("risk_criteria")
        scope_ids = None if request.user.is_superuser else request.user.get_allowed_scope_ids()
        if scope_ids is not None:
            qs = filter_queryset_by_scopes(qs, scope_ids)
        assessment = qs.filter(pk=assessment_id).first()
        if assessment is not None:
            criteria = assessment.risk_criteria
    l_choices = get_scale_choices("likelihood", criteria)
    i_choices = get_scale_choices("impact", criteria)
    return JsonResponse({
        "likelihood": [{"value": str(v), "label": l} for v, l in l_choices],
        "impact": [{"value": str(v), "label": l} for v, l in i_choices],
    })


# ── ISO 27005 Risk ──────────────────────────────────────────

ISO27005_FILTER_GROUPS = []
ISO27005_TEXT_FILTERS = [
    {"param": "description", "field": "description", "label": _l("Description")},
]
ISO27005_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "scenario", "label": _l("Scenario"), "always": True},
    {"key": "risk_level", "label": _l("Risk level")},
    {"key": "consolidated", "label": _l("Consolidated risk")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]


class ISO27005RiskListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin,
    SortableListMixin, ListView
):
    scope_parent_lookup = "assessment__scopes"
    model = ISO27005Risk
    template_name = "risks/iso27005_risk_list.html"
    context_object_name = "analyses"
    permission_required = "risks.iso27005.read"
    filter_groups = ISO27005_FILTER_GROUPS
    text_filters = ISO27005_TEXT_FILTERS
    columns = ISO27005_COLUMNS
    paginate_by = 50
    sortable_fields = {
        "reference": "reference",
        "threat": "threat__name",
        "vulnerability": "vulnerability__name",
        "likelihood": "combined_likelihood",
        "impact": "max_impact",
        "risk_level": "risk_level",
    }
    default_sort = "reference"
    search_fields = ["reference", "threat__name", "vulnerability__name"]

    def get_queryset(self):
        qs = super().get_queryset().select_related("assessment", "threat", "vulnerability")
        assessment_id = parse_uuid(self.request.GET.get("assessment"))
        if assessment_id:
            qs = qs.filter(assessment_id=assessment_id)
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class ISO27005RiskDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    scope_parent_lookup = "assessment__scopes"
    model = ISO27005Risk
    template_name = "risks/iso27005_risk_detail.html"
    context_object_name = "analysis"
    permission_required = "risks.iso27005.read"
    edit_url_name = "risks:iso27005-update"
    edit_permission = "risks.iso27005.update"


class ISO27005RiskCreateView(LoginRequiredMixin, PermissionRequiredMixin, HtmxFormMixin, CreatedByMixin, CreateView):
    model = ISO27005Risk
    form_class = ISO27005RiskCreateForm
    template_name = "risks/iso27005_risk_form.html"
    modal_template_name = "risks/iso27005_risk_form_modal.html"
    permission_required = "risks.iso27005.create"
    modal_title_create = _l("New ISO 27005 analysis")
    modal_title_update = _l("Edit ISO 27005 analysis")
    success_url = reverse_lazy("risks:iso27005-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        # Opened from an assessment : that assessment is the answer, when the
        # user may reach it. Anything else in the address names none.
        assessment = _assessment_named_in(self.request)
        if assessment is not None:
            initial["assessment"] = assessment.pk
        return initial


class ISO27005RiskUpdateView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, HtmxFormMixin, UpdateView):
    scope_parent_lookup = "assessment__scopes"
    model = ISO27005Risk
    form_class = ISO27005RiskUpdateForm
    template_name = "risks/iso27005_risk_form.html"
    modal_template_name = "risks/iso27005_risk_form_modal.html"
    permission_required = "risks.iso27005.update"
    modal_title_create = _l("New ISO 27005 analysis")
    modal_title_update = _l("Edit ISO 27005 analysis")
    success_url = reverse_lazy("risks:iso27005-list")
    land_on_record = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ISO27005RiskDeleteView(LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, DeleteView):
    scope_parent_lookup = "assessment__scopes"
    model = ISO27005Risk
    template_name = "risks/confirm_delete.html"
    permission_required = "risks.iso27005.delete"
    success_url = reverse_lazy("risks:iso27005-list")


class ISO27005RiskTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin, AdvancedFilterMixin,
    ScopeFilterMixin, SortableListMixin, ListView
):
    scope_parent_lookup = "assessment__scopes"
    model = ISO27005Risk
    permission_required = "risks.iso27005.read"
    template_name = "risks/iso27005_risk_table_body.html"
    context_object_name = "analyses"
    paginate_by = 50
    sortable_fields = ISO27005RiskListView.sortable_fields
    default_sort = ISO27005RiskListView.default_sort
    search_fields = ["reference", "threat__name", "vulnerability__name"]
    filter_groups = ISO27005_FILTER_GROUPS
    text_filters = ISO27005_TEXT_FILTERS

    def get_queryset(self):
        qs = super().get_queryset().select_related("assessment", "threat", "vulnerability")
        assessment_id = parse_uuid(self.request.GET.get("assessment"))
        if assessment_id:
            qs = qs.filter(assessment_id=assessment_id)
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class ISO27005ConsolidateView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Create or update a Risk entry from an ISO 27005 analysis."""

    permission_required = "risks.risk.create"

    def post(self, request, pk):
        analysis = get_scoped_object_or_404(request.user, 
            ISO27005Risk.objects.select_related("assessment", "threat", "vulnerability"),
            pk=pk,
        )
        if analysis.risk:
            messages.info(request, _("This analysis is already linked to a risk."))
            return redirect("risks:assessment-detail", pk=analysis.assessment_id)

        # Generate a unique reference
        assessment_ref = analysis.assessment.reference
        existing_count = Risk.objects.filter(assessment=analysis.assessment).count()
        reference = f"{assessment_ref}-R{existing_count + 1:03d}"
        # Ensure uniqueness
        while Risk.objects.filter(reference=reference).exists():
            existing_count += 1
            reference = f"{assessment_ref}-R{existing_count + 1:03d}"

        risk = Risk.objects.create(
            assessment=analysis.assessment,
            reference=reference,
            name=f"{analysis.threat.name} × {analysis.vulnerability.name}",
            description=analysis.description,
            risk_source="iso27005_analysis",
            source_entity_id=analysis.pk,
            source_entity_type="ISO27005Risk",
            impact_confidentiality=bool(analysis.impact_confidentiality),
            impact_integrity=bool(analysis.impact_integrity),
            impact_availability=bool(analysis.impact_availability),
            initial_likelihood=analysis.combined_likelihood,
            initial_impact=analysis.max_impact,
            current_likelihood=analysis.combined_likelihood,
            current_impact=analysis.max_impact,
            created_by=request.user,
        )
        # Copy affected assets
        risk.affected_essential_assets.set(analysis.affected_essential_assets.all())
        risk.affected_support_assets.set(analysis.affected_support_assets.all())

        # Link analysis to the new risk
        analysis.risk = risk
        analysis.save(update_fields=["risk"])

        messages.success(
            request,
            _("Risk \"%(ref)s\" created from the ISO 27005 analysis.") % {"ref": reference},
        )
        return redirect("risks:assessment-detail", pk=analysis.assessment_id)
