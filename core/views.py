# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import base64
import json
import re
import uuid as uuid_mod
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.db.models import (
    Case,
    Count,
    IntegerField,
    Prefetch,
    Q,
    Value,
    When,
)
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import formats, timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext as _, gettext_lazy, pgettext
from django.views import View
from django.views.generic import TemplateView

from core.changelog import get_changelog_between
from core.updates import update_status
from core.query_params import parse_date_param, parse_uuid
from core.dashboard import (
    DASHBOARD_WIDGETS,
    WIDGETS_BY_ID,
    resolve_layout,
    sanitize_layout,
    size_label,
)
from accounts.models import CompanySettings
from assets.models import (
    AssetDependency,
    AssetGroup,
    EssentialAsset,
    Supplier,
    SupplierDependency,
    SupplierRequirementReview,
    SupplierType,
    SupportAsset,
)
from assets.services.spof_detection import SpofDetector
from compliance.models import (
    ComplianceActionPlan,
    ComplianceAssessment,
    Framework,
    Requirement,
    RequirementMapping,
)
from context.models import Activity, Indicator, Issue, Objective, Role, Scope, Site, Stakeholder, SwotAnalysis
from context.views import build_indicator_slot, get_dashboard_indicator_slots
from continuity.models import BusinessImpactAnalysis, ContinuityExercise, ContinuityPlan, PlanActivation
from controls.models import Control, ControlTest
from documents.models import Policy, PolicyVersion
from incidents.models import Incident, SecurityEvent
from risks.models import (
    Risk,
    RiskAcceptance,
    RiskAssessment,
    RiskCriteria,
    RiskTreatmentPlan,
    Threat,
    Vulnerability,
)
from training.models import Competency, TrainingCampaign, TrainingCourse
from risks.views import (
    build_default_risk_matrix,
    build_risk_matrix,
    build_risk_treatment_flow,
)
from core.scoping import get_scoped_object_or_none


# Keep a Changelog category -> badge tone of the "What's new" popup.
_CHANGELOG_BADGE_VARIANTS = {
    "Added": "success",
    "Changed": "accent",
    "Fixed": "warning",
    "Removed": "danger",
}


class GeneralDashboardView(LoginRequiredMixin, TemplateView):
    template_name = "home.html"

    def _scope_ids(self):
        user = self.request.user
        if user.is_superuser:
            return None
        return user.get_allowed_scope_ids()

    def _filter_scoped(self, qs):
        scope_ids = self._scope_ids()
        if scope_ids is None:
            return qs
        # Through the one resolver : a model filed under the scopes of its
        # parent (a risk under its assessment) is restricted like the others.
        from core.scoping import filter_queryset_by_scopes

        return filter_queryset_by_scopes(qs, scope_ids)

    def _filter_scopes(self, qs):
        scope_ids = self._scope_ids()
        if scope_ids is None:
            return qs
        return qs.filter(id__in=scope_ids)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Local date (not UTC): timezone.now().date() can be a day off near
        # midnight in a non-UTC timezone, skewing the day-based counts below
        # (audits, deadlines, expiries). Same reasoning as the management-review
        # held_date fix.
        today = timezone.localdate()

        # Company identity shown in the dashboard header. Read-only access:
        # objects.first() instead of CompanySettings.get() to avoid creating
        # the singleton row on a GET request.
        ctx["company"] = CompanySettings.objects.first()

        # The first steps of a new instance : what to do first, until the
        # instance holds its first records (core/getting_started.py).
        from core.getting_started import first_steps_for

        ctx["first_steps"] = first_steps_for(self.request.user)

        # ── Gouvernance ──────────────────────────────────
        from core.lifecycle import reportable

        scopes = self._filter_scopes(Scope.objects.all())
        ctx["scope_count"] = scopes.count()
        # Authoritative (in-force) scopes : read the governance code set off the
        # scope lifecycle rather than hardcoding the step.
        ctx["active_scopes"] = reportable(scopes).select_related("parent_scope")[:5]
        ctx["issue_count"] = self._filter_scoped(Issue.objects.all()).count()
        ctx["stakeholder_count"] = self._filter_scoped(Stakeholder.objects.all()).count()
        ctx["objective_count"] = self._filter_scoped(Objective.objects.all()).count()
        # Show objectives in play: in-progress (active) and completed (achieved,
        # i.e. 100%). Draft / not-achieved / cancelled domain statuses are left
        # out, and archived objectives (lifecycle) are excluded outright -- the
        # status (progress) and workflow_state (lifecycle) are two separate axes.
        ctx["active_objectives"] = self._filter_scoped(
            Objective.objects.filter(status__in=["active", "achieved"])
            .exclude(workflow_state="archived")
        ).select_related("owner").prefetch_related(
            Prefetch("scopes", queryset=Scope.objects.select_related("parent_scope")),
        )[:10]
        ctx["role_count"] = self._filter_scoped(Role.objects.all()).count()
        ctx["site_count"] = self._filter_scoped(Site.objects.all()).count()
        ctx["mandatory_roles_no_user"] = self._filter_scoped(
            Role.objects.filter(is_mandatory=True)
        ).annotate(user_count=Count("assigned_users")).filter(user_count=0).count()
        ctx["swot_count"] = self._filter_scoped(SwotAnalysis.objects.all()).count()
        ctx["activity_count"] = self._filter_scoped(Activity.objects.all()).count()
        ctx["critical_activities_no_owner"] = self._filter_scoped(
            Activity.objects.filter(criticality="critical", owner__isnull=True)
        ).count()

        # ── Actifs ──────────────────────────────────────
        # Every figure goes through the scope resolver, the dependencies
        # included (a dependency is filed under the scopes of its asset).
        ctx["essential_count"] = self._filter_scoped(EssentialAsset.objects.all()).count()
        ctx["support_count"] = self._filter_scoped(SupportAsset.objects.all()).count()
        ctx["dependency_count"] = self._filter_scoped(AssetDependency.objects.all()).count()
        ctx["spof_detail"] = reachable_spof_detail(self.request.user)
        ctx["spof_count"] = sum(ctx["spof_detail"].values())
        ctx["eol_count"] = self._filter_scoped(SupportAsset.objects.filter(
            end_of_life_date__lte=today, workflow_state="active"
        )).count()
        ctx["personal_data_count"] = self._filter_scoped(EssentialAsset.objects.filter(
            personal_data=True
        )).count()
        ctx["supplier_count"] = self._filter_scoped(Supplier.objects.all()).count()
        ctx["expired_contract_count"] = self._filter_scoped(Supplier.objects.filter(
            contract_end_date__lt=today, status="active"
        )).count()
        ctx["supplier_dep_count"] = self._filter_scoped(SupplierDependency.objects.all()).count()
        ctx["supplier_spof_count"] = self._filter_scoped(SupplierDependency.objects.filter(
            is_single_point_of_failure=True
        )).count()
        # Supplier types are a configuration catalogue, filed under no scope.
        ctx["supplier_type_count"] = SupplierType.objects.count()
        ctx["group_count"] = self._filter_scoped(AssetGroup.objects.all()).count()

        # ── Gestion des risques ─────────────────────────
        ctx["risk_assessment_count"] = self._filter_scoped(
            RiskAssessment.objects.all()
        ).count()
        # A risk, its treatment plans and its acceptances are filed under the
        # scopes of the risk assessment they belong to.
        scoped_risks = self._filter_scoped(Risk.objects.all())
        ctx["risk_count"] = scoped_risks.count()
        ctx["treatment_plan_count"] = self._filter_scoped(RiskTreatmentPlan.objects.all()).count()
        ctx["treatment_in_progress_count"] = self._filter_scoped(RiskTreatmentPlan.objects.filter(
            workflow_state="in_progress"
        )).count()
        ctx["critical_risk_count"] = scoped_risks.filter(priority="critical").count()
        ctx["acceptance_count"] = self._filter_scoped(RiskAcceptance.objects.filter(
            workflow_state="active"
        )).count()
        ctx["expiring_acceptance_count"] = self._filter_scoped(RiskAcceptance.objects.filter(
            workflow_state="active",
            valid_until__lte=today + timedelta(days=30),
            valid_until__gte=today,
        )).count()
        ctx["threat_count"] = self._filter_scoped(Threat.objects.all()).count()
        ctx["vulnerability_count"] = self._filter_scoped(Vulnerability.objects.all()).count()

        # Top untreated risks by priority, for the right-rail "Priority risks"
        # widget. Critical first, then high; archived risks are excluded.
        priority_rank = Case(
            When(priority="critical", then=Value(0)),
            When(priority="high", then=Value(1)),
            When(priority="medium", then=Value(2)),
            When(priority="low", then=Value(3)),
            default=Value(4),
            output_field=IntegerField(),
        )
        ctx["priority_risks"] = list(
            scoped_risks.exclude(workflow_state="archived")
            .filter(priority__in=["critical", "high"])
            .select_related("risk_owner")
            .annotate(_priority_rank=priority_rank)
            .order_by("_priority_rank", "reference")[:6]
        )

        # Risk matrices
        criteria = dashboard_risk_criteria(self.request.user)
        all_risks = scoped_risks
        if criteria:
            ctx["matrix_criteria"] = criteria
            ctx["matrix_current"] = build_risk_matrix(
                all_risks, criteria, "current_likelihood", "current_impact"
            )
            ctx["matrix_residual"] = build_risk_matrix(
                all_risks, criteria, "residual_likelihood", "residual_impact"
            )
        # Fallback to default 5×5 matrix if no criteria or build returned None
        if not ctx.get("matrix_current"):
            ctx["matrix_current"] = build_default_risk_matrix(
                all_risks, "current_likelihood", "current_impact"
            )
        if not ctx.get("matrix_residual"):
            ctx["matrix_residual"] = build_default_risk_matrix(
                all_risks, "residual_likelihood", "residual_impact"
            )

        # Risk treatment flow (current level -> residual level), rendered as a
        # Sankey diagram above the matrices.
        ctx["risk_treatment_flow"] = build_risk_treatment_flow(all_risks, criteria)

        # ── Conformité ───────────────────────────────────
        # Per-framework compliance segments and the overall average come
        # from compliance.services (shared with the WebSocket refresh and
        # the predefined indicators).
        from compliance.services import (
            active_frameworks_for_scoring,
            annotate_compliance_segments,
        )

        frameworks = self._filter_scoped(Framework.objects.all())
        ctx["framework_count"] = frameworks.count()
        active_frameworks = annotate_compliance_segments(list(
            active_frameworks_for_scoring(self._filter_scoped(
                Framework.objects.all()
            )).annotate(
                na_count=Count("requirements", filter=Q(requirements__is_applicable=False)),
            ).select_related("owner").prefetch_related(
                Prefetch("scopes", queryset=Scope.objects.select_related("parent_scope")),
            )[:10]
        ))
        # Condense the compliance segments into the four buckets the dashboard
        # widget shows: compliant / non-compliant (partial + major) / not assessed
        # (planned + not assessed) / not applicable. The service computes segments
        # as percentages of the *applicable* requirements; here we rescale them to
        # the *total* (applicable + non-applicable) so a not-applicable slice can be
        # added, while the headline ``computed_compliance`` stays the
        # compliant-of-applicable proportion.
        for fw in active_frameworks:
            applicable = fw.req_count or 0
            na = getattr(fw, "na_count", 0) or 0
            total = applicable + na
            scale = (applicable / total) if total else 1
            fw.seg_conform = round((fw.seg_compliant or 0) * scale)
            fw.seg_nonconform = round(((fw.seg_partial or 0) + (fw.seg_non_compliant or 0)) * scale)
            fw.seg_unassessed = round(((fw.seg_evaluated or 0) + (fw.seg_not_assessed or 0)) * scale)
            # The not-applicable slice absorbs the rounding so the bar sums to 100%.
            fw.seg_na = max(0, 100 - fw.seg_conform - fw.seg_nonconform - fw.seg_unassessed) if na else 0

        ctx["active_frameworks"] = active_frameworks
        # Caption of the overall-compliance card: count the requirements that
        # actually feed the average (applicable, on the frameworks above).
        ctx["tracked_requirement_count"] = sum(
            fw.req_count or 0 for fw in active_frameworks
        )

        # Overall compliance: average of computed framework compliance levels
        if active_frameworks:
            vals = [fw.computed_compliance for fw in active_frameworks]
            ctx["overall_compliance"] = round(sum(vals) / len(vals))
        else:
            ctx["overall_compliance"] = 0

        # How the overall compliance moved over the last 30 days, drawn from
        # the daily snapshots of the same frameworks (never interpolated).
        from compliance.services import overall_compliance_trend, record_todays_snapshots_once, trend_summary

        record_todays_snapshots_once(active_frameworks)
        ctx["overall_compliance_trend"] = trend_summary(overall_compliance_trend(active_frameworks))

        # Indicators available to the per-indicator widget's config dialog
        # (each indicator can be placed as its own 1x1 widget).
        ctx["available_indicators"] = self._filter_scoped(Indicator.objects.filter(
            status="active",
        )).order_by("indicator_type", "name")

        # A requirement is filed under the scopes of its framework.
        requirements = self._filter_scoped(Requirement.objects.all())
        ctx["requirement_count"] = requirements.count()
        ctx["non_compliant_count"] = requirements.filter(
            compliance_status__in=["major_non_conformity", "minor_non_conformity"]
        ).count()
        ctx["assessment_count"] = self._filter_scoped(
            ComplianceAssessment.objects.all()
        ).count()

        # Ongoing audits: assessments whose window covers today, excluding
        # cancelled audits and draft "audit projects" (status DRAFT). Drives the
        # conditional ongoing-audits widget (hidden when there is none).
        from compliance.constants import AssessmentStatus

        def _audit_progress(audit):
            span = (audit.assessment_end_date - audit.assessment_start_date).days
            if span <= 0:
                return 100
            done = (today - audit.assessment_start_date).days
            return max(0, min(100, round(done / span * 100)))

        _ongoing_audits = ongoing_audits_queryset(self.request.user, today)
        _audit_status_tone = {
            AssessmentStatus.IN_PROGRESS: "accent",
            AssessmentStatus.COMPLETED: "success",
        }
        ctx["ongoing_audits"] = [
            {
                "audit": a,
                "time_progress": _audit_progress(a),
                "days_left": (a.assessment_end_date - today).days,
                "status_tone": _audit_status_tone.get(a.status, "secondary"),
            }
            for a in _ongoing_audits
        ]
        ctx["action_plan_count"] = self._filter_scoped(
            ComplianceActionPlan.objects.all()
        ).count()
        ctx["overdue_plan_count"] = self._filter_scoped(
            overdue_action_plans(today)
        ).count()
        ctx["mapping_count"] = self._filter_scoped(RequirementMapping.objects.all()).count()

        # ── Incidents : the notification clock ───────────
        # Not a count of incidents : the count nobody is judged on. What an
        # operator on a legal clock needs is the list of filings that are late
        # or still running, so that is what the widget gets, with the incidents
        # left open behind them as context.
        #
        # Gated on the read permission, unlike the aggregate counts above : this
        # block names individual obligations and their incidents, and a user
        # without `incidents.notification.read` must not read them off the
        # dashboard. Scope tenancy is applied on top by `_filter_scoped`, which
        # resolves the obligation's `scope_parent_lookup` back to its incident.
        user = self.request.user
        deadline_rows = []
        overdue_count = 0
        if user.is_superuser or user.has_perm("incidents.notification.read"):
            now = timezone.now()
            obligations = _filter_scoped(
                live_notification_obligations()
                .filter(due_at__isnull=False)
                .select_related("incident", "authority"),
                user,
            ).order_by("due_at")
            for obligation in obligations:
                # `is_overdue` is the model's own derived answer (never a stored
                # flag), so the widget and the register can never disagree.
                is_overdue = obligation.is_overdue
                hours = abs(obligation.due_at - now).total_seconds() / 3600
                if hours < 48:
                    remaining = _("%(hours)d h") % {"hours": round(hours)}
                else:
                    remaining = _("%(days)d d") % {"days": round(hours / 24)}
                if is_overdue:
                    overdue_count += 1
                    tone = "danger"
                elif hours <= 24:
                    tone = "warning"
                else:
                    tone = "secondary"
                deadline_rows.append({
                    "obligation": obligation,
                    "incident": obligation.incident,
                    "is_overdue": is_overdue,
                    "remaining": remaining,
                    "tone": tone,
                })
            # Late first (the most overdue at the top), then the tightest clock.
            deadline_rows.sort(key=lambda r: (not r["is_overdue"], r["obligation"].due_at))
        ctx["notification_deadlines"] = deadline_rows[:8]
        ctx["notification_deadline_count"] = len(deadline_rows)
        ctx["notification_overdue_count"] = overdue_count
        ctx["notification_running_count"] = len(deadline_rows) - overdue_count
        ctx["open_incident_count"] = (
            _filter_scoped(open_incidents(), user).count()
            if user.is_superuser or user.has_perm("incidents.incident.read")
            else 0
        )

        # ── Documents (module 7) ─────────────────────────
        ctx.update(documents_dashboard_context(user, today))

        # ── Controls (module 8) ──────────────────────────
        ctx.update(controls_dashboard_context(user, today))

        # ── Training (module 9) ──────────────────────────
        ctx.update(training_dashboard_context(user, today))
        # ── Business continuity (module 10) ──────────────
        from continuity.integrations import continuity_dashboard_context

        ctx.update(continuity_dashboard_context(user, today))

        # ── Today's actions ───────────────────────────
        # Presented as a prioritized to-do list rather than alarms: each
        # entry carries an action verb, a count and a link to the page
        # where the user can act on it.
        def _action(count, label, url_name, icon):
            return {
                "count": count,
                "label": label % {"count": count},
                "url": reverse(url_name),
                "icon": icon,
            }

        priority_items = []
        if ctx["critical_risk_count"]:
            priority_items.append(_action(
                ctx["critical_risk_count"],
                _("Treat %(count)d critical risk(s)"),
                "risks:risk-list", "bi-fire",
            ))
        if ctx["non_compliant_count"]:
            priority_items.append(_action(
                ctx["non_compliant_count"],
                _("Bring %(count)d requirement(s) back into compliance"),
                "compliance:requirement-list", "bi-clipboard-x",
            ))
        if ctx["overdue_plan_count"]:
            priority_items.append(_action(
                ctx["overdue_plan_count"],
                _("Reschedule %(count)d overdue action plan(s)"),
                "compliance:action-plan-list", "bi-calendar-x",
            ))

        plan_items = []
        if ctx["mandatory_roles_no_user"]:
            plan_items.append(_action(
                ctx["mandatory_roles_no_user"],
                _("Assign %(count)d mandatory role(s) without user"),
                "context:role-list", "bi-person-plus",
            ))
        if ctx["critical_activities_no_owner"]:
            plan_items.append(_action(
                ctx["critical_activities_no_owner"],
                _("Name an owner for %(count)d critical activity(ies)"),
                "context:activity-list", "bi-person-exclamation",
            ))
        if ctx["eol_count"]:
            plan_items.append(_action(
                ctx["eol_count"],
                _("Plan the replacement of %(count)d asset(s) past end of life"),
                "assets:support-asset-list", "bi-cpu",
            ))
        if ctx["expired_contract_count"]:
            plan_items.append(_action(
                ctx["expired_contract_count"],
                _("Renew %(count)d expired supplier contract(s)"),
                "assets:supplier-list", "bi-file-earmark-text",
            ))
        # Single points of failure, one entry per dependency type
        # (replaces the standalone SPOF banner)
        spof_targets = [
            ("asset", _("Remove %(count)d single point(s) of failure between assets"),
             "assets:dependency-list", "bi-share"),
            ("supplier", _("Remove %(count)d single point(s) of failure on suppliers"),
             "assets:supplier-dependency-list", "bi-truck"),
            ("site_asset", _("Remove %(count)d single point(s) of failure between sites and assets"),
             "assets:site-asset-dependency-list", "bi-building"),
            ("site_supplier", _("Remove %(count)d single point(s) of failure between sites and suppliers"),
             "assets:site-supplier-dependency-list", "bi-buildings"),
        ]
        for key, label, url_name, icon in spof_targets:
            if ctx["spof_detail"][key]:
                plan_items.append(_action(
                    ctx["spof_detail"][key], label, url_name, icon,
                ))

        watch_items = []
        if ctx["expiring_acceptance_count"]:
            watch_items.append(_action(
                ctx["expiring_acceptance_count"],
                _("Review %(count)d risk acceptance(s) expiring within 30 days"),
                "risks:acceptance-list", "bi-hourglass-split",
            ))

        action_groups = [
            {"key": "priority", "title": pgettext("today actions group", "Priority"), "tone": "high", "items": priority_items},
            {"key": "plan", "title": _("To plan"), "tone": "medium", "items": plan_items},
            {"key": "watch", "title": _("To watch"), "tone": "low", "items": watch_items},
        ]
        ctx["today_action_groups"] = [g for g in action_groups if g["items"]]

        # ── Deadlines & events (rendered inside Today's actions) ──
        calendar_items = attach_deadline_responsibles(
            build_upcoming_deadlines(self.request.user, today)
        )
        ctx["calendar_items"] = calendar_items
        overdue_event_count = sum(1 for e in calendar_items if e["overdue"])

        ctx["today_action_count"] = sum(
            item["count"] for g in action_groups for item in g["items"]
        ) + overdue_event_count

        # ── Ask Cairn: a snapshot of the day's metrics, synthesised by the LLM ──
        # The widget posts this snapshot to the briefing endpoint, which asks the
        # configured model (Mistral) to write a short synthesis and renders it.
        # The deterministic point count is only a fallback (assistant off / loading).
        #
        # Only the *urgent* items feed the summary: the "Priority" group (tone
        # "high" - critical risks, non-compliant requirements, overdue plans). The
        # lower-priority "to plan" / "to watch" items are deliberately left out so
        # the briefing stays focused and the user is not buried under a long
        # to-do list (those remain visible in the full Today's actions / tasks).
        # The kept items are listed under the summary as the references it draws
        # on (each links to where the user can act).
        _ac_points = [
            {**item, "tone": g["tone"]}
            for g in ctx["today_action_groups"]
            if g["tone"] == "high"
            for item in g["items"]
        ]
        ctx["ask_cairn_references"] = _ac_points
        ctx["ask_cairn_point_count"] = len(_ac_points)
        ctx["ask_cairn_audit_count"] = len(ctx["ongoing_audits"])
        _ac_metrics = {
            "critical_risks_to_treat": ctx["critical_risk_count"],
            "non_compliant_requirements": ctx["non_compliant_count"],
            "overdue_action_plans": ctx["overdue_plan_count"],
            # Ongoing audits are context worth surfacing (only when there are
            # any: the non-zero filter below keeps "0 audits" out of the payload,
            # so the model never states that there is no audit).
            "ongoing_audits": ctx["ask_cairn_audit_count"],
        }
        # Worth a briefing when there is at least one urgent item or an audit to
        # mention.
        if _ac_points or ctx["ongoing_audits"]:
            data = {"overall_compliance_pct": ctx["overall_compliance"]}
            data.update({k: v for k, v in _ac_metrics.items() if v})
        else:
            data = {}
        ctx["ask_cairn_data"] = data
        ctx["ask_cairn_data_json"] = json.dumps(data)

        # ── Collapsible section state (persisted per user) ──
        ctx["today_actions_collapsed"] = "today_actions" in (
            self.request.user.collapsed_sections or []
        )

        # ── Changelog popup ──────────────────────────────
        user = self.request.user
        app_version = settings.APP_VERSION
        if app_version and app_version != "dev" and user.last_seen_version != app_version:
            changelog_entries = get_changelog_between(user.last_seen_version, app_version)
            if changelog_entries:
                # Each Keep a Changelog category carries its badge tone, so
                # the template renders {% badge %} without a colour chain.
                ctx["changelog_entries"] = [
                    (version, [
                        {
                            "category": category,
                            "variant": _CHANGELOG_BADGE_VARIANTS.get(category, "secondary"),
                            "items": items,
                        }
                        for category, items in sections.items()
                    ])
                    for version, sections in changelog_entries
                ]
                ctx["changelog_new_version"] = app_version

        # ── Configurable widget grid ─────────────────────
        # Whether each singleton widget has something to show. A visible widget
        # with no data is hidden in normal mode but still shown (as a removable
        # placeholder) in edit mode. Indicator widgets derive this from whether a
        # valid indicator is selected (handled per instance below).
        widget_has_data = {
            "overall_compliance": True,
            "compliance_by_framework": bool(active_frameworks),
            "active_objectives": bool(ctx["active_objectives"]),
            "upcoming_deadlines": bool(calendar_items),
            "priority_risks": bool(ctx["priority_risks"]),
            "ongoing_audits": bool(ctx["ongoing_audits"]),
            # Shown while there is a clock running or an incident still open :
            # "no deadline, but three incidents open" is itself worth reading.
            "notification_deadlines": bool(
                ctx["notification_deadlines"] or ctx["open_incident_count"]
            ),
            # Shown while there is something to act on : a review overdue, a
            # document left without a version in force, or a campaign running.
            "documents": bool(
                ctx["documents_overdue_count"]
                or ctx["documents_without_version_count"]
                or ctx["documents_running_campaigns"]
            ),
            # Shown once the register holds a planned or implemented control,
            # or while a test is overdue or a failed run awaits its finding.
            "controls": bool(
                ctx["controls_reportable_count"]
                or ctx["controls_overdue_test_count"]
                or ctx["controls_runs_awaiting_finding_count"]
            ),
            # Shown while a campaign runs or an active competency is required of someone.
            "training": bool(ctx["training_running_campaigns"] or ctx["training_required_people"]),
            # Shown once a plan is active, or while an activation is running.
            "continuity": bool(
                ctx["continuity_active_plan_count"] or ctx["continuity_active_activations"]
            ),
            "risk_treatment_flow": bool(ctx.get("risk_treatment_flow")),
            "risk_matrix_current": bool(ctx.get("matrix_current")),
            "risk_matrix_residual": bool(ctx.get("matrix_residual")),
            # The briefing always renders (it shows an all-clear when nothing's up).
            "ask_cairn": True,
        }

        resolved = resolve_layout(user.dashboard_layout)

        # Pre-fetch every indicator referenced by an indicator widget in one
        # query (avoids an N+1 across instances).
        indicator_ids = [
            e["params"].get("indicator")
            for e in resolved
            if e["id"] == "indicator" and e["params"].get("indicator")
        ]
        indicators_by_id = {}
        if indicator_ids:
            indicators_by_id = {
                str(ind.pk): ind
                # Among the indicators the user may reach : an indicator
                # placed on the dashboard and since moved out of reach leaves
                # its widget empty rather than showing another scope's value.
                for ind in self._filter_scoped(Indicator.objects.filter(
                    id__in=indicator_ids
                )).prefetch_related("measurements")
            }

        def _place(entry):
            widget = WIDGETS_BY_ID[entry["id"]]
            size = entry["size"]
            params = entry["params"]
            item = {
                "key": entry["key"],
                "widget": widget,
                "size": size,
                "cols": widget.cols(size),
                "rows": widget.rows(size),
                "row_tracks": widget.row_tracks(size),
                "w": widget.width(size),
                "h": widget.height(size),
                "visible": entry["visible"],
                "zone": entry["zone"],
                "params": params,
                "params_json": json.dumps(params),
                "configurable": widget.configurable,
                "size_options": [(s, size_label(s)) for s in widget.sizes],
                "slot": None,
            }
            if widget.id == "indicator":
                ind = indicators_by_id.get(params.get("indicator"))
                item["slot"] = (
                    build_indicator_slot(ind, bool(params.get("show_chart"))) if ind else None
                )
                item["has_data"] = item["slot"] is not None
            else:
                item["has_data"] = widget_has_data.get(widget.id, True)
                if widget.id == "overall_compliance":
                    # Right-anchor offset for the target label so it never
                    # overflows the bar (sits under the marker at `target`%).
                    item["target_right"] = max(0, min(100, 100 - (params.get("target") or 80)))
            return item

        placed = [_place(e) for e in resolved]
        ctx["dashboard_widgets"] = placed
        # Split into the zones, preserving order within each.
        ctx["dashboard_main_widgets"] = [p for p in placed if p["zone"] == "main"]
        ctx["dashboard_rail_top_widgets"] = [p for p in placed if p["zone"] == "rail_top"]
        ctx["dashboard_rail_bottom_widgets"] = [p for p in placed if p["zone"] == "rail_bottom"]

        # "Add a widget" gallery: one tile per widget *type*. A singleton's tile
        # is hidden while it is on the dashboard; a "multiple" widget's tile is
        # always available (it can be added again as a fresh instance).
        visible_singleton_ids = {
            p["widget"].id for p in placed if not p["widget"].multiple and p["visible"]
        }
        ctx["dashboard_gallery_widgets"] = [
            {
                "widget": w,
                "multiple": w.multiple,
                "available": w.multiple or w.id not in visible_singleton_ids,
            }
            for w in DASHBOARD_WIDGETS
        ]
        ctx["dashboard_gallery_has_available"] = any(
            g["available"] for g in ctx["dashboard_gallery_widgets"]
        )

        # Clone source for adding indicator widgets from the gallery: a hidden,
        # unconfigured indicator widget the editor JS duplicates per instance.
        ind_widget = WIDGETS_BY_ID["indicator"]
        ctx["indicator_widget_template"] = {
            "key": "__TEMPLATE__",
            "widget": ind_widget,
            "size": ind_widget.default_size,
            "cols": ind_widget.cols(ind_widget.default_size),
            "rows": ind_widget.rows(ind_widget.default_size),
            "row_tracks": ind_widget.row_tracks(ind_widget.default_size),
            "w": ind_widget.width(ind_widget.default_size),
            "h": ind_widget.height(ind_widget.default_size),
            "visible": True,
            "zone": "main",
            "params": ind_widget.default_params(),
            "params_json": json.dumps(ind_widget.default_params()),
            "configurable": True,
            "size_options": [(s, size_label(s)) for s in ind_widget.sizes],
            "slot": None,
            "has_data": False,
        }

        # Clone source for adding section headings from the gallery: a hidden,
        # untitled bare widget the editor JS duplicates per instance (a section
        # always renders, so it carries has_data=True - never an empty placeholder).
        sec_widget = WIDGETS_BY_ID["section"]
        ctx["section_widget_template"] = {
            "key": "__TEMPLATE__",
            "widget": sec_widget,
            "size": sec_widget.default_size,
            "cols": sec_widget.cols(sec_widget.default_size),
            "rows": sec_widget.rows(sec_widget.default_size),
            "row_tracks": sec_widget.row_tracks(sec_widget.default_size),
            "w": sec_widget.width(sec_widget.default_size),
            "h": sec_widget.height(sec_widget.default_size),
            "visible": True,
            "zone": "main",
            "params": sec_widget.default_params(),
            "params_json": json.dumps(sec_widget.default_params()),
            "configurable": True,
            "size_options": [(s, size_label(s)) for s in sec_widget.sizes],
            "slot": None,
            "has_data": True,
        }

        return ctx


class ChangelogDismissView(LoginRequiredMixin, View):
    """Mark the current app version as seen by the user (dismiss changelog popup)."""

    def post(self, request, *args, **kwargs):
        version = settings.APP_VERSION
        if version and version != "dev":
            request.user.last_seen_version = version
            request.user.save(update_fields=["last_seen_version"])
        return JsonResponse({"ok": True})


class ScopeFocusView(LoginRequiredMixin, View):
    """Focus the interface on one scope, or on every scope again.

    POST ``scope`` (an identifier, empty for every scope) and ``next``, the
    page to return to. A scope the user does not reach answers as an unknown
    one. A plain form post : it works without scripts.
    """

    def post(self, request, *args, **kwargs):
        from django.utils.http import url_has_allowed_host_and_scheme

        from core.scope_focus import set_focus
        from core.scoping import get_scoped_object_or_404

        raw = (request.POST.get("scope") or "").strip()
        pk = parse_uuid(raw)
        if raw and pk is None:
            raise Http404
        scope = get_scoped_object_or_404(request.user, Scope, pk=pk) if pk else None
        set_focus(request, scope)
        target = request.POST.get("next") or ""
        if not url_has_allowed_host_and_scheme(
            target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            target = reverse("home")
        return redirect(target)


class NavCountsView(LoginRequiredMixin, View):
    """``{url: count}`` for the pages of one module of the sidebar.

    Fetched when the module unfolds, so a page render never pays for the
    counters of the modules nobody opens.
    """

    def get(self, request, key, *args, **kwargs):
        from core.navigation import section_counts

        response = JsonResponse({"counts": section_counts(request, key)})
        response["Cache-Control"] = "private, no-store"
        return response


class FirstStepsVisibilityView(LoginRequiredMixin, View):
    """Hide the dashboard's first steps for the reader, or bring them back.

    POST ``show=1`` to bring them back, anything else hides them. A plain
    form post : it works without scripts, and returns to the dashboard.
    """

    def post(self, request, *args, **kwargs):
        from core.getting_started import set_dismissed

        set_dismissed(request.user, hidden=request.POST.get("show") != "1")
        return redirect("home")


class UpdateCheckView(LoginRequiredMixin, View):
    """The About modal's "a newer version exists" line.

    Loaded on demand rather than rendered with the page : the check reaches out
    to GitHub, and that should happen when someone asks what version they are
    running, not on every page view. See ``core.updates``.
    """

    def get(self, request, *args, **kwargs):
        return render(request, "core/update_status.html", {"status": update_status()})


class SectionCollapseToggleView(LoginRequiredMixin, View):
    """Persist the collapsed/expanded state of a collapsible UI section per user."""

    # Allow-list of section keys that may be toggled (avoids storing arbitrary keys).
    ALLOWED_SECTIONS = {"today_actions"}

    def post(self, request, *args, **kwargs):
        try:
            payload = json.loads(request.body or "{}")
        except (ValueError, TypeError):
            return JsonResponse({"ok": False, "error": "invalid_body"}, status=400)

        section = payload.get("section")
        if section not in self.ALLOWED_SECTIONS:
            return JsonResponse({"ok": False, "error": "unknown_section"}, status=400)

        collapsed = bool(payload.get("collapsed"))
        sections = list(request.user.collapsed_sections or [])
        if collapsed and section not in sections:
            sections.append(section)
        elif not collapsed and section in sections:
            sections = [s for s in sections if s != section]

        if sections != (request.user.collapsed_sections or []):
            request.user.collapsed_sections = sections
            request.user.save(update_fields=["collapsed_sections"])
        return JsonResponse({"ok": True, "collapsed": collapsed})


class DashboardLayoutSaveView(LoginRequiredMixin, View):
    """Persist the user's personal dashboard widget layout.

    Expects a JSON body ``{"layout": [{"id", "size", "visible"}, ...]}``. The
    payload is sanitised against the widget registry before being stored, so an
    out-of-date or malformed client can never corrupt the saved arrangement.
    """

    def post(self, request, *args, **kwargs):
        try:
            payload = json.loads(request.body or "{}")
        except (ValueError, TypeError):
            return JsonResponse({"ok": False, "error": "invalid_body"}, status=400)

        layout = sanitize_layout(payload.get("layout"))
        request.user.dashboard_layout = layout
        request.user.save(update_fields=["dashboard_layout"])
        return JsonResponse({"ok": True, "layout": layout})


# Emoji (and the ZWJ / variation-selector glue that builds compound emoji).
_EMOJI_RE = re.compile(
    "(?:[\U0001F1E6-\U0001FAFF\U00002600-\U000027BF\U00002B00-\U00002BFF"
    "\U00002190-\U000021FF\U0000FE00-\U0000FE0F\U0000200D\U000023E9-\U000023FA"
    "\U00002B05-\U00002B07\U00002934\U00002935\U00003297\U00003299]+)"
)


def _move_emojis_to_paragraph_start(html):
    """Enforce the emoji rule the model is asked to follow but sometimes doesn't:
    at most one emoji per paragraph, at the very start (before any text or bold
    lead-in), never in the middle or at the end. Extra emojis are dropped."""

    def fix(m):
        inner = m.group(1)
        found = _EMOJI_RE.findall(inner)
        if not found:
            return m.group(0)
        cleaned = re.sub(r"\s{2,}", " ", _EMOJI_RE.sub("", inner)).strip()
        return f"<p>{found[0]} {cleaned}</p>"

    return re.sub(r"<p>(.*?)</p>", fix, html, flags=re.DOTALL)


def _safe_briefing_html(text):
    """Escape the briefing text, then re-allow only ``<p>`` / ``<b>`` / ``<strong>``.

    The model returns the briefing as a couple of ``<p>`` paragraphs with a bold
    lead-in; everything else (including any echoed user-supplied name, and any
    tag with attributes) stays escaped, so the widget can render the result as
    HTML without an injection risk.
    """
    from django.utils.html import escape

    safe = escape(text or "")
    for tag in ("p", "b", "strong"):
        safe = safe.replace(f"&lt;{tag}&gt;", f"<{tag}>").replace(f"&lt;/{tag}&gt;", f"</{tag}>")
    return safe


class DashboardAskCairnBriefingView(LoginRequiredMixin, View):
    """Generate (and cache per day) the Ask Cairn LLM briefing for the posted
    metrics snapshot. Fetched asynchronously by the widget so the dashboard never
    blocks on the model. Returns ``{ok: False}`` when the assistant is off or the
    model is unavailable (the widget then keeps its deterministic fallback)."""

    # Allow-listed metric keys; values are coerced to a non-negative int so a
    # client can neither inflate the LLM payload nor inject arbitrary content.
    ALLOWED_METRICS = {
        "overall_compliance_pct", "critical_risks_to_treat", "non_compliant_requirements",
        "overdue_action_plans", "risk_acceptances_expiring_within_30d",
        "assets_past_end_of_life", "expired_supplier_contracts",
        "mandatory_roles_without_owner", "critical_activities_without_owner",
        "single_points_of_failure", "upcoming_deadlines_within_30d",
    }

    def post(self, request, *args, **kwargs):
        if not settings.AI_ASSISTANT_ENABLED:
            return JsonResponse({"ok": False})
        try:
            payload = json.loads(request.body or "{}")
        except (ValueError, TypeError):
            return JsonResponse({"ok": False}, status=400)
        raw = payload.get("data")
        if not isinstance(raw, dict):
            return JsonResponse({"ok": False}, status=400)
        data = {}
        for key in self.ALLOWED_METRICS:
            value = raw.get(key)
            if isinstance(value, bool):  # bool is an int subclass; reject it
                continue
            if isinstance(value, int) and 0 <= value <= 1_000_000:
                data[key] = value
        # Rich ongoing-audit details, built from the database (never from the
        # client), so the briefing can name who / what is audited safely.
        audits = ongoing_audits_brief(request.user, timezone.localdate())
        if audits:
            data["ongoing_audits"] = audits
        if not data:
            return JsonResponse({"ok": False})

        from assistant.briefing import get_or_generate_briefing

        result = get_or_generate_briefing(request.user, request.LANGUAGE_CODE or "en", data)
        if not result:
            return JsonResponse({"ok": False})
        generated = parse_datetime(result.get("generated_at") or "") or timezone.now()
        generated = timezone.localtime(generated)
        disclaimer = _(
            "AI-generated summary on %(date)s at %(time)s, powered by %(provider)s."
        ) % {
            "date": formats.date_format(generated, "SHORT_DATE_FORMAT"),
            "time": formats.time_format(generated, "TIME_FORMAT"),
            "provider": result["provider"],
        }
        text = _safe_briefing_html(result["text"])
        text = _move_emojis_to_paragraph_start(text)
        text = _inject_people_chips(
            text, ongoing_audit_people(request.user, timezone.localdate())
        )
        return JsonResponse({"ok": True, "text": text, "disclaimer": disclaimer})


class DashboardIndicatorWidgetPartialView(LoginRequiredMixin, TemplateView):
    """Render a single indicator widget's body for a given indicator + chart flag.

    Used by the editor to refresh an indicator widget's card in place after it is
    (re)configured, and by the WebSocket refresh to update its live value, both
    without a full page reload. Returns the unconfigured placeholder when no
    valid indicator is supplied.
    """

    template_name = "dashboard/widgets/indicator.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        indicator_id = self.request.GET.get("indicator") or ""
        show_chart = self.request.GET.get("chart") in ("1", "true", "True")
        slot = None
        if indicator_id:
            try:
                # Among the indicators the user may reach : a widget is not a
                # way to read the indicator of another scope by its id.
                ind = get_scoped_object_or_none(
                    self.request.user,
                    Indicator.objects.prefetch_related("measurements"),
                    pk=indicator_id, status="active",
                )
            except (ValueError, ValidationError):
                ind = None
            if ind:
                slot = build_indicator_slot(ind, show_chart)
        ctx["placed"] = {
            "slot": slot,
            "params": {"indicator": indicator_id, "show_chart": show_chart},
        }
        return ctx


class DashboardModuleCompletenessPartialView(LoginRequiredMixin, TemplateView):
    """The rows of the *Completeness by module* widget, loaded after the page.

    Adding up the completeness of every record of every module the user may
    open reads each record : the widget asks for it once the dashboard is on
    screen, so the page itself never waits for it.
    """

    template_name = "dashboard/widgets/_module_completeness_rows.html"

    def get_context_data(self, **kwargs):
        from core.module_completeness import module_completeness

        ctx = super().get_context_data(**kwargs)
        ctx["modules"] = module_completeness(self.request.user)
        return ctx


class DashboardIndicatorsPartialView(LoginRequiredMixin, TemplateView):
    """Return only the indicators partial for WebSocket-triggered refreshes."""

    template_name = "includes/dashboard_indicators.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["dashboard_indicator_slots"] = get_dashboard_indicator_slots(self.request.user)
        ctx["available_indicators"] = _filter_scoped(Indicator.objects.filter(
            status="active",
        ), self.request.user).order_by("indicator_type", "name")
        ctx["dashboard_indicator_chart_ids"] = self.request.user.dashboard_indicator_charts or []
        return ctx


class CalendarView(LoginRequiredMixin, TemplateView):
    template_name = "calendar.html"


class KanbanBoardView(LoginRequiredMixin, TemplateView):
    """Unified read-only To do / Doing / Done board across modules."""

    template_name = "kanban.html"

    def get_context_data(self, **kwargs):
        from django.utils import timezone

        from core.kanban import COLUMN_ORDER, DONE, build_kanban_columns

        ctx = super().get_context_data(**kwargs)
        columns = build_kanban_columns(self.request.user)
        # The preview under the board places a card on the board's own steps
        # (To do, Doing, Done) and counts the days to its due date.
        today = timezone.localdate()
        steps = [{"key": col["key"], "label": col["label"]} for col in columns]
        for col in columns:
            position = COLUMN_ORDER.index(col["key"])
            for card in col["cards"]:
                card["days_to_due"] = (card["due_date"] - today).days if card["due_date"] else None
                if card["progress"] is not None:
                    # Five segments of 20 %, rounded half up (35 % fills two).
                    filled = int(card["progress"] / 20 + 0.5)
                    card["progress_segments"] = [index < filled for index in range(5)]
                card["steps"] = [
                    {
                        **step,
                        "state": "done" if index < position or (index == position and col["key"] == DONE)
                        else "current" if index == position else "ahead",
                    }
                    for index, step in enumerate(steps)
                ]
        ctx["columns"] = columns
        return ctx


class KanbanBoardDataView(LoginRequiredMixin, View):
    """JSON feed backing the unified Kanban board."""

    def get(self, request):
        from core.kanban import build_kanban_columns, serialize_card

        columns = build_kanban_columns(request.user)
        data = [
            {
                "key": col["key"],
                "label": col["label"],
                "count": col["count"],
                "cards": [serialize_card(c) for c in col["cards"]],
            }
            for col in columns
        ]
        return JsonResponse({"columns": data})


# ── Shared calendar event fetcher ────────────────────────────


def _safe_reverse(url_name, pk):
    try:
        return reverse(url_name, kwargs={"pk": pk})
    except Exception:
        return ""


def _is_datetime_field(model, name):
    """Whether ``model.name`` stores a date-time rather than a plain date."""
    try:
        return model._meta.get_field(name).get_internal_type() == "DateTimeField"
    except Exception:
        return False


def _filter_scoped(qs, user):
    """Restrict a queryset to what ``user`` may see, through the one resolver.

    ``core.scoping`` knows the three ways a model reaches ``context.Scope``
    (its own ``scopes`` M2M, a ``scope_parent_lookup`` inherited from a parent
    row, or nothing). Calling it means a child entity such as an incident's
    notification obligation or an evidence item is filtered here exactly as it
    is in the register views, the API and the MCP layer, instead of falling
    through to "no filtering" the way a local copy of the M2M test does.
    """
    if user.is_superuser:
        return qs
    scope_ids = user.get_allowed_scope_ids()
    if scope_ids is None:
        return qs
    from core.scoping import filter_queryset_by_scopes

    return filter_queryset_by_scopes(qs, scope_ids)


def reachable_spof_detail(user):
    """Single points of failure the dashboard counts for ``user``, per type.

    The detection runs on the whole dependency graph (whether a dependency is
    the only way to an asset depends on every other dependency), but only the
    dependencies the user reaches are counted : a figure on the dashboard is
    never a view into another scope.
    """
    results = SpofDetector().detect_all()
    from assets.models import SiteAssetDependency, SiteSupplierDependency

    kinds = {
        "asset": ("asset_dependencies", AssetDependency),
        "supplier": ("supplier_dependencies", SupplierDependency),
        "site_asset": ("site_asset_dependencies", SiteAssetDependency),
        "site_supplier": ("site_supplier_dependencies", SiteSupplierDependency),
    }
    unrestricted = user.is_superuser or user.get_allowed_scope_ids() is None
    detail = {}
    for key, (result_key, model) in kinds.items():
        flagged = [d["id"] for d in results[result_key] if d["is_spof"]]
        if not unrestricted and flagged:
            reachable = {
                str(pk) for pk in _filter_scoped(
                    model.objects.filter(pk__in=flagged), user,
                ).values_list("pk", flat=True)
            }
            flagged = [pk for pk in flagged if pk in reachable]
        detail[key] = len(flagged)
    return detail


def dashboard_risk_criteria(user):
    """The risk criteria the dashboard matrices are drawn on, for ``user``.

    Chosen among the criteria the user reaches or that one of their risk
    assessments names (a risk assessment may use criteria filed under another
    scope) : the default one first, then a validated one. ``None`` when there
    is none, and the dashboard falls back to the generic 5x5 matrix.
    """
    criteria = RiskCriteria.objects.all()
    if not (user.is_superuser or user.get_allowed_scope_ids() is None):
        named = _filter_scoped(RiskAssessment.objects.all(), user).filter(
            risk_criteria__isnull=False,
        ).values("risk_criteria")
        reachable = _filter_scoped(RiskCriteria.objects.all(), user).values("pk")
        criteria = criteria.filter(Q(pk__in=reachable) | Q(pk__in=named))
    return (
        criteria.filter(is_default=True).first()
        or criteria.filter(workflow_state="validated").first()
    )


ALL_CATEGORIES = [
    "risk_assessment", "compliance_assessment", "action_plan",
    "treatment_plan", "scope", "objective", "framework", "swot",
    "acceptance", "supplier_review",
    "notification_deadline", "post_incident_review", "evidence_retention",
    "documents", "controls", "training",
    "documents", "controls", "continuity",
]

# Category label, shared by the upcoming-deadlines list and the iCal feed so a
# category is named the same wherever it surfaces.
CATEGORY_LABELS = {
    "risk_assessment": gettext_lazy("Risk assessments"),
    "compliance_assessment": gettext_lazy("Compliance assessments"),
    "action_plan": gettext_lazy("Action plans"),
    "treatment_plan": gettext_lazy("Treatment plans"),
    "scope": gettext_lazy("Scopes"),
    "objective": gettext_lazy("Objectives"),
    "framework": gettext_lazy("Frameworks"),
    "swot": gettext_lazy("SWOT analyses"),
    "acceptance": gettext_lazy("Risk acceptances"),
    "supplier_review": gettext_lazy("Supplier reviews"),
    "notification_deadline": gettext_lazy("Notification deadlines"),
    "post_incident_review": gettext_lazy("Post-incident reviews"),
    "evidence_retention": gettext_lazy("Evidence retention"),
    "documents": gettext_lazy("Documents"),
    "controls": gettext_lazy("Controls"),
    "training": gettext_lazy("Training"),
    "continuity": gettext_lazy("Business continuity"),
}


def get_calendar_events(user, start=None, end=None, categories=None):
    """Fetch calendar events for *user*. Returns list of event dicts."""
    from core.lifecycle import reportable

    # ``start`` / ``end`` may come straight from the ``?start=`` / ``?end=``
    # query params (CalendarEventsView). Coerce them to dates so a malformed
    # value (e.g. ``notadate``) is ignored instead of raising ValidationError
    # when it reaches the ORM date filter. Already-parsed dates pass through.
    start = parse_date_param(start)
    end = parse_date_param(end)

    events = []
    if not categories:
        categories = ALL_CATEGORIES

    # `deadline=True` marks dates that represent something due (reviews,
    # target dates, expiries) as opposed to informational dates (effective
    # dates, analysis dates): the dashboard uses it to surface overdue items.
    # `done` is a per-object predicate flagging items already concluded
    # (closed / completed / cancelled): their dates stay on the calendar
    # but are no longer actionable.
    # `kind` (and `kind_start` / `kind_end` for ranges) names the nature of
    # the date (review, expiry, effective date, target date...) so consumers
    # can say what the event is instead of just when it falls.
    def _responsible_pk(obj, responsible):
        # The FK id only (no extra query), kept as a JSON-safe string so the raw
        # events stay serialisable for the calendar feed; resolved to a user in
        # build_upcoming_deadlines.
        if not responsible:
            return None
        rid = getattr(obj, f"{responsible}_id", None)
        return str(rid) if rid else None

    def add(queryset, date_field, category, color, url_name, label_prefix="", deadline=False, done=None, kind="", responsible=""):
        queryset = reportable(queryset)
        # A statutory clock is a date-time (72 hours, not 3 days), but every
        # consumer of this feed - the month grid, the upcoming list, the iCal
        # export - works in whole days. So a date-time field is filtered and
        # emitted on its *local* calendar day: the day the deadline falls on in
        # the reader's timezone, never the UTC one, and always the plain
        # ``YYYY-MM-DD`` the consumers already parse. The exact hour stays where
        # it is acted on, on the obligation itself.
        is_datetime = _is_datetime_field(queryset.model, date_field)
        day_lookup = f"{date_field}__date" if is_datetime else date_field
        filters = {f"{date_field}__isnull": False}
        if start:
            filters[f"{day_lookup}__gte"] = start
        if end:
            filters[f"{day_lookup}__lte"] = end
        for obj in queryset.filter(**filters):
            plain_title = str(obj)
            title = f"{label_prefix}{plain_title}" if label_prefix else plain_title
            value = getattr(obj, date_field)
            events.append({
                "title": title,
                "plain_title": plain_title,
                "start": (
                    timezone.localdate(value) if is_datetime else value
                ).isoformat(),
                "color": color,
                "category": category,
                "url": _safe_reverse(url_name, obj.pk),
                "is_deadline": deadline,
                "is_done": bool(done and done(obj)),
                "kind": kind,
                "responsible_pk": _responsible_pk(obj, responsible),
            })

    def add_range(queryset, sf, ef, category, color, url_name, deadline=False, done=None, kind_start="", kind_end="", responsible=""):
        queryset = reportable(queryset)
        qs = queryset.filter(
            Q(**{f"{sf}__isnull": False}) | Q(**{f"{ef}__isnull": False})
        )
        if start:
            qs = qs.filter(
                Q(**{f"{ef}__gte": start})
                | Q(**{f"{ef}__isnull": True, f"{sf}__gte": start})
            )
        if end:
            qs = qs.filter(
                Q(**{f"{sf}__lte": end})
                | Q(**{f"{sf}__isnull": True, f"{ef}__lte": end})
            )
        for obj in qs:
            s = getattr(obj, sf)
            e = getattr(obj, ef)
            if not s and not e:
                continue
            ev = {
                "title": str(obj),
                "plain_title": str(obj),
                "color": color,
                "category": category,
                "url": _safe_reverse(url_name, obj.pk),
                "is_deadline": deadline,
                "is_done": bool(done and done(obj)),
                "kind_start": kind_start,
                "kind_end": kind_end,
                "responsible_pk": _responsible_pk(obj, responsible),
            }
            if s and e:
                ev["start"] = min(s, e).isoformat()
                if s != e:
                    ev["end"] = max(s, e).isoformat()
            else:
                ev["start"] = (s or e).isoformat()
            events.append(ev)

    if "risk_assessment" in categories:
        qs = _filter_scoped(RiskAssessment.objects.all(), user)
        add(qs, "assessment_date", "risk_assessment", "#ef4444",
            "risks:assessment-detail", kind=pgettext("risk", "Assessment date"), responsible="assessor")
        add(qs, "next_review_date", "risk_assessment", "#fca5a5",
            "risks:assessment-detail", _("Review: "), deadline=True, kind=_("Review"), responsible="assessor")

    if "compliance_assessment" in categories:
        qs = _filter_scoped(ComplianceAssessment.objects.all(), user)
        add_range(qs, "assessment_start_date", "assessment_end_date",
                  "compliance_assessment", "#2340A8",
                  "compliance:assessment-detail",
                  kind_start=_("Audit start"), kind_end=_("Audit end"),
                  responsible="assessor")

    if "action_plan" in categories:
        from compliance.constants import ActionPlanStatus

        qs = _filter_scoped(ComplianceActionPlan.objects.all(), user)
        add_range(qs, "start_date", "target_date",
                  "action_plan", "#f59e0b",
                  "compliance:action-plan-detail", deadline=True,
                  done=lambda o: o.status in (ActionPlanStatus.CLOSED, ActionPlanStatus.CANCELLED),
                  kind_start=_("Start date"), kind_end=_("Target date"),
                  responsible="owner")

    if "treatment_plan" in categories:
        from risks.constants import TreatmentPlanStatus

        qs = RiskTreatmentPlan.objects.all()
        add_range(qs, "start_date", "target_date",
                  "treatment_plan", "#475569",
                  "risks:treatment-plan-detail", deadline=True,
                  done=lambda o: o.status in (TreatmentPlanStatus.COMPLETED, TreatmentPlanStatus.CANCELLED),
                  kind_start=_("Start date"), kind_end=_("Target date"))

    if "scope" in categories:
        qs = Scope.objects.all()
        add(qs, "effective_date", "scope", "#06b6d4", "context:scope-detail",
            kind=_("Effective date"))
        add(qs, "review_date", "scope", "#67e8f9",
            "context:scope-detail", _("Review: "), deadline=True, kind=_("Review"))

    if "objective" in categories:
        from context.constants import ObjectiveStatus

        def objective_done(o):
            return o.status in (
                ObjectiveStatus.ACHIEVED,
                ObjectiveStatus.NOT_ACHIEVED,
                ObjectiveStatus.CANCELLED,
            )

        qs = _filter_scoped(Objective.objects.all(), user)
        add(qs, "target_date", "objective", "#14b8a6",
            "context:objective-detail", deadline=True, done=objective_done,
            kind=_("Target date"), responsible="owner")
        add(qs, "review_date", "objective", "#5eead4",
            "context:objective-detail", _("Review: "), deadline=True, done=objective_done,
            kind=_("Review"), responsible="owner")

    if "framework" in categories:
        qs = _filter_scoped(Framework.objects.all(), user)
        add(qs, "effective_date", "framework", "#3b82f6",
            "compliance:framework-detail", kind=_("Effective date"))
        add(qs, "expiry_date", "framework", "#93c5fd",
            "compliance:framework-detail", _("Expiry: "), deadline=True, kind=_("Expiry"))
        add(qs, "review_date", "framework", "#bfdbfe",
            "compliance:framework-detail", _("Review: "), deadline=True, kind=_("Review"))

    if "swot" in categories:
        qs = _filter_scoped(SwotAnalysis.objects.all(), user)
        add(qs, "analysis_date", "swot", "#ec4899", "context:swot-detail",
            kind=_("Analysis date"))
        add(qs, "review_date", "swot", "#f9a8d4",
            "context:swot-detail", _("Review: "), deadline=True, kind=_("Review"))

    if "acceptance" in categories:
        from risks.constants import AcceptanceStatus

        def acceptance_done(o):
            return o.status in (AcceptanceStatus.REVOKED, AcceptanceStatus.RENEWED)

        # An acceptance is titled after its risk : joined, not read per row.
        qs = RiskAcceptance.objects.select_related("risk")
        add(qs, "valid_until", "acceptance", "#f97316",
            "risks:acceptance-detail", deadline=True, done=acceptance_done,
            kind=_("Valid until"))
        add(qs, "review_date", "acceptance", "#fdba74",
            "risks:acceptance-detail", _("Review: "), deadline=True, done=acceptance_done,
            kind=_("Review"))

    if "supplier_review" in categories:
        filters = {"review_date__isnull": False}
        if start:
            filters["review_date__gte"] = start
        if end:
            filters["review_date__lte"] = end
        qs = SupplierRequirementReview.objects.select_related(
            "supplier_requirement__supplier"
        ).filter(**filters)
        for review in qs:
            supplier_name = review.supplier_requirement.supplier.name
            title = f"{supplier_name} : {review.supplier_requirement.title}"
            events.append({
                "title": title,
                "plain_title": title,
                "start": review.review_date.isoformat(),
                "color": "#d946ef",
                "category": "supplier_review",
                "url": _safe_reverse(
                    "assets:supplier-requirement-detail",
                    review.supplier_requirement.pk,
                ),
                "is_deadline": True,
                "kind": _("Review"),
            })

    # ── Incidents (module 6) ─────────────────────────────
    # Only the dates a diary is actually kept for. An incident's own stamps
    # (occurred / detected / contained / closed) are a chronology, read on the
    # incident itself, and a response action's `due_at` is an intra-incident
    # task measured in hours : neither is something anyone plans a month
    # around, and both would bury the three dates below.

    if "notification_deadline" in categories:
        # The statutory clock, and the reason this module has a calendar at all.
        # `reportable()` already drops the obligations nobody has registered
        # yet; `done` then greys out the ones nothing is owed on any more (the
        # filing is recorded, or the decision was that none was required).
        from incidents.models import IncidentNotification

        qs = _filter_scoped(
            IncidentNotification.objects.select_related("incident", "authority"),
            user,
        )
        add(qs, "due_at", "notification_deadline", "#b91c1c",
            "incidents:notification-detail", _("Deadline: "), deadline=True,
            done=lambda o: o.sent_at is not None or o.is_terminal_state,
            kind=_("Notification deadline"))

    if "post_incident_review" in categories:
        from incidents.models import PostIncidentReview

        qs = _filter_scoped(
            PostIncidentReview.objects.select_related("incident", "facilitator"),
            user,
        )
        add(qs, "scheduled_date", "post_incident_review", "#8b5cf6",
            "incidents:review-detail", deadline=True,
            done=lambda o: o.is_terminal_state,
            kind=_("Scheduled date"), responsible="facilitator")
        # ISO 27001 clause 10.2 d) : the date the corrective actions are to be
        # verified. Held to the same standard as any other commitment, which is
        # to say it belongs on the calendar rather than in someone's memory.
        add(qs, "effectiveness_review_date", "post_incident_review", "#c4b5fd",
            "incidents:review-detail", _("Effectiveness: "), deadline=True,
            done=lambda o: (
                o.effectiveness_reviewed_at is not None or o.is_terminal_state
            ),
            kind=_("Effectiveness review date"), responsible="facilitator")

    if "evidence_retention" in categories:
        # A permission to destroy, never an instruction : the date is on the
        # calendar so custody is reviewed, not so anything is deleted. An
        # artefact under legal hold is `done` : the hold suspends the question.
        from incidents.models import IncidentEvidence

        qs = _filter_scoped(
            IncidentEvidence.objects.select_related("incident", "collected_by"),
            user,
        )
        add(qs, "retention_until", "evidence_retention", "#78716c",
            "incidents:evidence-detail", _("Retention: "), deadline=True,
            done=lambda o: o.legal_hold or o.is_terminal_state,
            kind=_("Retention until"), responsible="collected_by")

    # ── Documents (module 7) ─────────────────────────────
    if "documents" in categories:
        from documents.constants import CAMPAIGN_RUNNING
        from documents.models import AcknowledgementCampaign

        # The review date of every active document (`reportable()` drops the
        # drafts and the retired ones), and the due date of the campaigns that
        # count in reports : running ones are live, closed ones are done.
        add(_filter_scoped(Policy.objects.select_related("owner"), user),
            "next_review_date", "documents", "#4f46e5", "documents:policy-detail",
            _("Review: "), deadline=True, kind=_("Review"), responsible="owner")
        add(_filter_scoped(AcknowledgementCampaign.objects.select_related("policy_version__policy"), user),
            "due_date", "documents", "#a5b4fc", "documents:acknowledgementcampaign-detail",
            _("Acknowledgement: "), deadline=True,
            done=lambda o: o.workflow_state != CAMPAIGN_RUNNING,
            kind=_("Due date"), responsible="created_by")

    # ── Controls (module 8) ──────────────────────────────
    # The next due date of every active test (`reportable()` keeps the active
    # ones : a draft or retired test is never due, RG-CTL-08), within the
    # reader's scopes through the control, for the readers of tests only.
    if "controls" in categories and (user.is_superuser or user.has_perm("controls.test.read")):
        add(_filter_scoped(ControlTest.objects.select_related("control"), user),
            "next_due_date", "controls", "#65a30d", "controls:controltest-detail",
            _("Control test: "), deadline=True, kind=_("Due date"), responsible="tester")

    # ── Training (module 9) ──────────────────────────────
    # The due date of the campaigns that count in reports (running ones are
    # live, closed ones are done) and the start of their sessions, for the
    # readers of campaigns, within their scopes.
    if "training" in categories and (user.is_superuser or user.has_perm("training.campaign.read")):
        from training.constants import CAMPAIGN_RUNNING as TRAINING_RUNNING
        from training.models import TrainingCampaign

        campaigns = _filter_scoped(TrainingCampaign.objects.select_related("course"), user)
        add(campaigns, "due_date", "training", "#0f766e", "training:campaign-detail",
            _("Training: "), deadline=True,
            done=lambda o: o.workflow_state != TRAINING_RUNNING,
            kind=_("Due date"), responsible="trainer")
        add(campaigns.filter(session_date__isnull=False), "session_date", "training", "#0f766e",
            "training:campaign-detail", _("Training session: "),
            done=lambda o: o.workflow_state != TRAINING_RUNNING,
            kind=_("Session"), responsible="trainer")

    # ── Business continuity (module 10) ──────────────────
    if "continuity" in categories:
        events.extend(_continuity_events(user, start, end))

    return events


def _continuity_events(user, start, end):
    """The continuity dates of the calendar (README §8), each for the readers
    of its feature and within their scopes : the next exercise of every active
    plan, the planned exercises of the active plans and the review date of
    every validated impact analysis (RG-BCM-13, RG-BCM-20).

    A planned exercise is a draft of its lifecycle, but its date is the
    commitment the calendar exists to show; an exercise of a plan that is not
    active is left out. The review date of an analysis is derived from its
    validation, so it is computed here rather than filtered in the database.
    """
    from continuity.constants import EXERCISE_PLANNED
    from continuity.models import BusinessImpactAnalysis, ContinuityExercise, ContinuityPlan
    from core.lifecycle import reportable, reportable_states

    def in_window(day):
        return day is not None and (not start or day >= start) and (not end or day <= end)

    def event(obj, day, prefix, color, url_name, kind, responsible_pk, done=False):
        return {
            "title": f"{prefix}{obj}", "plain_title": str(obj), "start": day.isoformat(), "color": color,
            "category": "continuity", "url": _safe_reverse(url_name, obj.pk), "is_deadline": True,
            "is_done": done, "kind": kind, "responsible_pk": str(responsible_pk) if responsible_pk else None,
        }

    events = []
    if user.is_superuser or user.has_perm("continuity.plan.read"):
        for plan in _filter_scoped(reportable(ContinuityPlan.objects.all()), user).exclude(next_exercise_due=None):
            if in_window(plan.next_exercise_due):
                events.append(event(plan, plan.next_exercise_due, _("Exercise due: "), "#0e7490",
                                    "continuity:plan-detail", _("Next exercise"), plan.owner_id))
    if user.is_superuser or user.has_perm("continuity.exercise.read"):
        planned = _filter_scoped(ContinuityExercise.objects.filter(
            workflow_state=EXERCISE_PLANNED, plan__workflow_state__in=reportable_states(ContinuityPlan),
        ), user)
        for exercise in planned:
            if in_window(exercise.scheduled_on):
                events.append(event(exercise, exercise.scheduled_on, _("Exercise: "), "#0e7490",
                                    "continuity:exercise-detail", _("Scheduled on"), exercise.facilitator_id))
    if user.is_superuser or user.has_perm("continuity.bia.read"):
        for analysis in _filter_scoped(reportable(BusinessImpactAnalysis.objects.all()), user):
            review = analysis.next_review_date
            if in_window(review):
                events.append(event(analysis, review, _("Review: "), "#0e7490",
                                    "continuity:analysis-detail", _("Review"), analysis.owner_id))
    return events


def training_dashboard_context(user, today):
    """Context of the *Training* dashboard widget (module 9, README §8).

    Running campaigns with their completion rate (``training.campaign.read``),
    and the coverage of the active competencies with the number of people
    whose competency has expired (``training.competency.read``). Each block is
    scope-filtered; the statuses are derived (RG-TRN-14), never stored.
    """
    from core.lifecycle import reportable
    from training.constants import CAMPAIGN_RUNNING, CompetencyStatus, EnrolmentStatus
    from training.matrix import build_matrix
    from training.models import Competency, TrainingCampaign

    ctx = {
        "training_running_campaigns": [],
        "training_running_campaign_count": 0,
        "training_coverage": None,
        "training_required_people": 0,
        "training_expired_count": 0,
        "training_missing_count": 0,
    }
    if user.is_superuser or user.has_perm("training.campaign.read"):
        running = _filter_scoped(
            TrainingCampaign.objects.filter(workflow_state=CAMPAIGN_RUNNING).select_related("course"),
            user,
        ).order_by("due_date", "reference")
        ctx["training_running_campaign_count"] = running.count()
        rows = []
        for campaign in running[:5]:
            counts = campaign.counts
            rows.append({
                "campaign": campaign,
                "rate": campaign.completion_rate,
                "completed": counts[EnrolmentStatus.COMPLETED],
                "pending": counts[EnrolmentStatus.PENDING],
                "is_overdue": campaign.is_overdue,
            })
        ctx["training_running_campaigns"] = rows
    if user.is_superuser or user.has_perm("training.competency.read"):
        competencies = list(
            _filter_scoped(reportable(Competency.objects.all()), user)
            .prefetch_related("required_for_roles", "required_for_groups", "satisfied_by")
            .distinct()
        )
        rows = build_matrix(competencies, today=today)
        cells = [cell for row in rows for cell in row.cells.values()]
        if cells:
            covered = sum(1 for cell in cells if cell.covered)
            ctx["training_coverage"] = round(100 * covered / len(cells))
            ctx["training_required_people"] = len(rows)
            ctx["training_expired_count"] = sum(1 for cell in cells if cell.status == CompetencyStatus.EXPIRED)
            ctx["training_missing_count"] = sum(1 for cell in cells if cell.status == CompetencyStatus.MISSING)
    return ctx


def documents_dashboard_context(user, today):
    """Context of the *Documents* dashboard widget (module 7, README §8).

    Each block is gated on its own read permission, because the widget names
    individual documents and campaigns, and scope-filtered through
    ``core.scoping``. "Active" and "in force" are read off the lifecycles
    (``reportable()``), "overdue" is derived from the date (RG-DOC-12), never
    a stored flag.
    """
    from core.lifecycle import reportable
    from documents.constants import CAMPAIGN_RUNNING, AcknowledgementStatus
    from documents.models import AcknowledgementCampaign

    ctx = {
        "documents_overdue": [],
        "documents_overdue_count": 0,
        "documents_without_version": [],
        "documents_without_version_count": 0,
        "documents_running_campaigns": [],
        "documents_running_campaign_count": 0,
    }
    if user.is_superuser or user.has_perm("documents.policy.read"):
        active = _filter_scoped(reportable(Policy.objects.select_related("owner")), user)
        overdue = active.filter(next_review_date__isnull=False, next_review_date__lt=today).order_by(
            "next_review_date", "reference",
        )
        ctx["documents_overdue_count"] = overdue.count()
        ctx["documents_overdue"] = [
            {"policy": p, "days_late": (today - p.next_review_date).days} for p in overdue[:5]
        ]
        in_force = reportable(PolicyVersion.objects.all()).values("policy_id")
        without = active.exclude(pk__in=in_force).order_by("reference")
        ctx["documents_without_version_count"] = without.count()
        ctx["documents_without_version"] = list(without[:5])
    if user.is_superuser or user.has_perm("documents.acknowledgement.read"):
        running = _filter_scoped(
            AcknowledgementCampaign.objects.filter(workflow_state=CAMPAIGN_RUNNING)
            .select_related("policy_version__policy"),
            user,
        ).order_by("due_date", "reference")
        ctx["documents_running_campaign_count"] = running.count()
        rows = []
        for campaign in running[:5]:
            counts = campaign.counts
            rows.append({
                "campaign": campaign,
                "rate": campaign.completion_rate,
                "acknowledged": counts[AcknowledgementStatus.ACKNOWLEDGED],
                "pending": counts[AcknowledgementStatus.PENDING],
                "is_overdue": campaign.is_overdue,
            })
        ctx["documents_running_campaigns"] = rows
    return ctx


def controls_dashboard_context(user, today):
    """Context of the *Controls* dashboard widget (module 8, README §8).

    The control figures need ``controls.control.read``, the test and run
    figures ``controls.test.read``; every queryset goes through
    ``core.scoping``. Steps are read off the lifecycles (``reportable()`` and
    the step constants), overdue is derived from the date (RG-CTL-07) and the
    effectiveness from the stored derived value (RG-CTL-14).
    """
    from controls.constants import CONTROL_IMPLEMENTED, ControlEffectiveness, RunResult
    from controls.models import ControlTestRun
    from core.lifecycle import reportable

    ctx = {
        "controls_reportable_count": 0,
        "controls_implemented_count": 0,
        "controls_tested_count": 0,
        "controls_effective_count": 0,
        "controls_effective_rate": None,
        "controls_overdue_tests": [],
        "controls_overdue_test_count": 0,
        "controls_runs_awaiting_finding": [],
        "controls_runs_awaiting_finding_count": 0,
    }
    if user.is_superuser or user.has_perm("controls.control.read"):
        controls = _filter_scoped(reportable(Control.objects.all()), user)
        ctx["controls_reportable_count"] = controls.count()
        ctx["controls_implemented_count"] = controls.filter(workflow_state=CONTROL_IMPLEMENTED).count()
        tested = controls.exclude(effectiveness=ControlEffectiveness.NOT_TESTED)
        ctx["controls_tested_count"] = tested.count()
        ctx["controls_effective_count"] = tested.filter(effectiveness=ControlEffectiveness.EFFECTIVE).count()
        if ctx["controls_tested_count"]:
            ctx["controls_effective_rate"] = round(
                ctx["controls_effective_count"] / ctx["controls_tested_count"] * 100
            )
    if user.is_superuser or user.has_perm("controls.test.read"):
        overdue = _filter_scoped(
            reportable(ControlTest.objects.filter(next_due_date__isnull=False, next_due_date__lt=today))
            .select_related("control", "tester"),
            user,
        ).order_by("next_due_date", "reference")
        ctx["controls_overdue_test_count"] = overdue.count()
        ctx["controls_overdue_tests"] = [
            {"test": t, "days_late": (today - t.next_due_date).days} for t in overdue[:5]
        ]
        # RG-CTL-16 : a validated partial / failed run nobody has raised the
        # finding of yet.
        awaiting = _filter_scoped(
            reportable(ControlTestRun.objects.filter(
                result__in=[RunResult.PARTIAL, RunResult.FAIL], findings__isnull=True,
            )).select_related("test__control"),
            user,
        ).order_by("-performed_on", "reference")
        ctx["controls_runs_awaiting_finding_count"] = awaiting.count()
        ctx["controls_runs_awaiting_finding"] = list(awaiting[:5])
    return ctx


def open_incidents():
    """Incidents still being handled, whatever step they are on.

    "Open" is read off the incident lifecycle rather than a status list : a step
    counts while it counts in reports (so a draft nobody has declared does not)
    and is not an exit (so a closed or reclassified incident does not either).
    Adding a step to the lifecycle therefore changes what is open with no change
    here.

    Shared by the Kanban board and the notification-deadline widget. Unscoped on
    purpose : each caller applies its own tenancy filter.
    """
    from core.lifecycle import resolve_lifecycle
    from incidents.models import Incident

    open_codes = [
        step.code
        for step in resolve_lifecycle(Incident).steps
        if step.counts_in_reports and not step.is_archived
    ]
    return Incident.objects.filter(workflow_state__in=open_codes)


def overdue_action_plans(today):
    """Action plans past their target date that are still to be carried out.

    "Still to be carried out" is read off the action plan lifecycle, never a
    status list : every step but an exit (closed, cancelled, archived). Shared
    by the dashboard page and its live refresh, which kept two different lists
    (the refresh excluded a "completed" step action plans do not have, so it
    counted the closed plans as overdue). Unscoped on purpose : each caller
    applies its own tenancy filter.
    """
    from core.lifecycle import resolve_lifecycle

    exits = [
        step.code
        for step in resolve_lifecycle(ComplianceActionPlan).steps
        if step.is_archived
    ]
    return ComplianceActionPlan.objects.filter(target_date__lt=today).exclude(
        workflow_state__in=exits,
    )


def live_notification_obligations():
    """Notification obligations still owed : the register's open clock.

    "Owed" is read off the notification lifecycle, never a status list : a step
    counts while it counts in reports (so a draft nobody has registered does
    not) and is not an exit (so a "not required" decision, a closed question,
    does not either). A recorded filing (``sent_at``) settles the obligation,
    whatever step it has since reached.

    Shared by the Kanban board (which dates an incident card by the nearest
    deadline still owed on it) and the notification-deadline dashboard widget,
    so both answer "what is still owed" identically. Unscoped on purpose : each
    caller applies its own tenancy filter.
    """
    from core.lifecycle import resolve_lifecycle
    from incidents.models import IncidentNotification

    live_codes = [
        step.code
        for step in resolve_lifecycle(IncidentNotification).steps
        if step.counts_in_reports and not step.is_archived
    ]
    return IncidentNotification.objects.filter(
        workflow_state__in=live_codes, sent_at__isnull=True,
    )


def build_upcoming_deadlines(user, today, categories=None):
    """Upcoming dates for the next 30 days, plus overdue deadlines
    (reviews, target dates, expiries) from the last 90 days, flagged as
    overdue instead of showing a negative day count.

    Each item carries the next milestone (`due`): for ranged events the
    start date until the range has begun, then the end date (the
    deadline). Shared by the dashboard's Today's actions card and the
    calendar page's Upcoming events card so both lists agree.
    """
    category_labels = CATEGORY_LABELS
    raw_events = get_calendar_events(
        user,
        start=today - timedelta(days=90),
        end=today + timedelta(days=30),
        categories=categories,
    )
    items = []
    for ev in raw_events:
        # Concluded items (closed / completed / cancelled plans,
        # achieved objectives...) are no longer actionable: they stay
        # on the calendar but leave the upcoming lists.
        if ev.get("is_done"):
            continue
        start_d = date.fromisoformat(ev["start"])
        end_d = date.fromisoformat(ev["end"]) if ev.get("end") else None
        # For ranges, the next milestone is the start while it has not
        # begun, then the end (the deadline). Showing the range start
        # unconditionally yielded "in -131 days" for plans already started.
        if end_d and start_d >= today:
            due = start_d
            kind = ev.get("kind_start") or ev.get("kind")
        else:
            due = end_d or start_d
            kind = (ev.get("kind_end") if end_d else None) or ev.get("kind")
        if due > today + timedelta(days=30):
            continue
        overdue = due < today
        # Past dates only matter when something is due: informational
        # dates (effective dates, analysis dates) are dropped.
        if overdue and not ev.get("is_deadline"):
            continue
        items.append({
            # The nature of the date lives in `kind`; the title stays
            # free of the "Review: " / "Expiry: " prefixes.
            "title": ev.get("plain_title") or ev["title"],
            "url": ev.get("url"),
            "color": ev["color"],
            # ``str()`` : the labels are lazy (module-level), and this list is
            # serialised straight to JSON by the calendar's upcoming endpoint.
            "category_label": str(category_labels.get(ev["category"], ev["category"])),
            "kind": kind,
            "due": due,
            "overdue": overdue,
            "days_left": (due - today).days,
            # JSON-safe FK id only; the dashboard resolves it to a user (photo +
            # name) via attach_deadline_responsibles, while the calendar feed
            # keeps the items serialisable.
            "responsible_pk": ev.get("responsible_pk"),
        })
    items.sort(key=lambda e: e["due"])
    return items


def attach_deadline_responsibles(items):
    """Resolve each item's `responsible_pk` to a `responsible` user in one query.

    Kept out of :func:`build_upcoming_deadlines` so its items stay JSON
    serialisable for the calendar feed; only UI consumers (the dashboard widget)
    that render the photo + name call this.
    """
    pks = {it["responsible_pk"] for it in items if it.get("responsible_pk")}
    users = {}
    if pks:
        from accounts.models import User

        users = {str(u.pk): u for u in User.objects.filter(pk__in=pks)}
    for it in items:
        it["responsible"] = users.get(it.get("responsible_pk"))
    return items


def ongoing_audits_queryset(user, today):
    """Compliance assessments whose window covers ``today``, scoped to ``user``.

    Excludes cancelled audits and draft "audit projects" (status DRAFT). Shared by
    the dashboard widget and the Ask Cairn briefing so both agree on what counts
    as an audit currently under way.
    """
    from compliance.constants import AssessmentStatus

    from core.scoping import filter_queryset_by_scopes

    qs = ComplianceAssessment.objects.all()
    # None means "no scope restriction" (a superuser, or a group that allows
    # every scope) : filtering on it raised and took the whole dashboard down
    # for every such user who is not a superuser.
    scope_ids = user.get_allowed_scope_ids()
    if scope_ids is not None:
        qs = filter_queryset_by_scopes(qs, scope_ids)
    return (
        qs.filter(
            assessment_start_date__lte=today,
            assessment_end_date__gte=today,
        )
        .exclude(workflow_state__in=[AssessmentStatus.DRAFT, AssessmentStatus.CANCELLED])
        .select_related("assessor")
        .prefetch_related("frameworks", "scopes")
        .order_by("assessment_end_date", "name")
    )


def ongoing_audits_brief(user, today):
    """Server-built details of the ongoing audits, for the Ask Cairn LLM payload.

    Returns a list of ``{name, covers_entire_scope, audited_scopes, standards
    (name + framework type), lead_auditor, start_date, end_date, progress (once
    started)}`` (capped), built from the database rather than the client, so the
    briefing can name who
    / what is audited without trusting client strings. ``covers_entire_scope`` is
    true when every root scope (a perimeter with no parent) is selected, i.e. the
    audit spans the whole perimeter.
    """
    from context.models import Scope

    root_scope_ids = set(
        Scope.objects.filter(parent_scope__isnull=True).values_list("id", flat=True)
    )
    brief = []
    for a in ongoing_audits_queryset(user, today)[:10]:
        scope_ids = {s.id for s in a.scopes.all()}
        entry = {
            "name": a.name,
            "covers_entire_scope": bool(root_scope_ids) and root_scope_ids <= scope_ids,
            "audited_scopes": [s.name for s in a.scopes.all()],
            # Each standard carries its framework type (standard / law / regulation
            # / ...) so the briefing can call it a norme, une loi, etc.
            "standards": [
                {"name": fw.short_name or fw.name, "type": fw.type}
                for fw in a.frameworks.all()
            ],
            "lead_auditor": a.assessor.display_name,
            "start_date": a.assessment_start_date.isoformat(),
            "end_date": a.assessment_end_date.isoformat(),
        }
        # Progress so far, only once some requirements carry a verdict, so audits
        # that have not started are not described with a misleading "0 %".
        audited = (
            a.compliant_count + a.major_non_conformity_count
            + a.minor_non_conformity_count + a.observation_count
            + a.improvement_opportunity_count + a.strength_count
        )
        if audited:
            entry["progress"] = {
                "requirements_audited": audited,
                "requirements_total": a.total_requirements,
                # Compliance rate over the requirements already audited.
                "compliance_rate_pct": a.compliance_pct,
                "major_non_conformities": a.major_non_conformity_count,
                "minor_non_conformities": a.minor_non_conformity_count,
                "observations": a.observation_count,
                "improvement_opportunities": a.improvement_opportunity_count,
            }
        brief.append(entry)
    return brief


def ongoing_audit_people(user, today):
    """Distinct people the briefing may name (the ongoing audits' lead auditors),
    for rendering a photo + name chip in place of the plain name."""
    seen, people = set(), []
    for a in ongoing_audits_queryset(user, today)[:10]:
        u = a.assessor
        if u and u.pk not in seen:
            seen.add(u.pk)
            people.append(u)
    return people


def _person_chip_html(user):
    """A trusted photo + name chip for a user (avatar or initials fallback)."""
    from django.utils.html import escape

    from accounts.templatetags.accounts_tags import initials
    from core.minerals import pebble

    name = escape(user.display_name or "")
    avatar = user.avatar_32 or user.avatar
    # The avatar is a pebble, the user's own outline (as {% pebble user.pk %}).
    shape = f'style="border-radius:{pebble(f"pebble:{user.pk}")};"'
    if avatar:
        media = f'<img class="ask-cairn__chip-img" {shape} src="{escape(avatar)}" alt="">'
    else:
        media = (
            f'<span class="ask-cairn__chip-img ask-cairn__chip-img--fb" {shape}>'
            f'{escape(initials(user.display_name or ""))}</span>'
        )
    return f'<span class="ask-cairn__chip">{media}{name}</span>'


def _inject_people_chips(html, people):
    """Replace each person's name in the already-sanitised briefing HTML with a
    server-built photo + name chip. A single regex pass (longest names first)
    avoids re-matching inside an injected chip and handles overlapping names."""
    import re

    from django.utils.html import escape

    by_name = {escape(u.display_name): u for u in people if u.display_name}
    if not by_name:
        return html
    pattern = re.compile(
        "|".join(re.escape(n) for n in sorted(by_name, key=len, reverse=True))
    )
    return pattern.sub(lambda m: _person_chip_html(by_name[m.group(0)]), html)


class CalendarEventsView(LoginRequiredMixin, View):
    """Return calendar events as JSON."""

    def get(self, request):
        events = get_calendar_events(
            request.user,
            start=request.GET.get("start"),
            end=request.GET.get("end"),
            categories=request.GET.getlist("categories") or None,
        )
        return JsonResponse(events, safe=False)


class CalendarUpcomingView(LoginRequiredMixin, View):
    """Return the upcoming-deadlines list as JSON.

    Backs the calendar page's "Upcoming events" card. Unlike the raw
    events feed, each item carries its next milestone (`due`), the
    overdue flag and the precomputed day count, so the client never
    does date arithmetic on range starts (issue #112: "in -131 days").
    """

    def get(self, request):
        today = timezone.localdate()
        items = build_upcoming_deadlines(
            request.user,
            today,
            categories=request.GET.getlist("categories") or None,
        )
        for item in items:
            item["due"] = item["due"].isoformat()
            item["kind"] = str(item["kind"]) if item["kind"] else ""
        return JsonResponse({"items": items})


# ── iCal subscription feed ──────────────────────────────────


class ICalFeedView(View):
    """Serve an iCal (.ics) feed authenticated via HTTP Basic Auth + calendar_token."""

    def get(self, request):
        user = self._authenticate(request)
        if user is None:
            resp = HttpResponse(status=401)
            resp["WWW-Authenticate"] = 'Basic realm="Cairn Calendar"'
            return resp

        from icalendar import Calendar, Event as ICalEvent

        today = timezone.localdate()
        start_iso = (today - timedelta(days=90)).isoformat()
        end_iso = (today + timedelta(days=365)).isoformat()
        events = get_calendar_events(user, start=start_iso, end=end_iso)

        cal = Calendar()
        cal.add("prodid", "-//Cairn//Calendar//EN")
        cal.add("version", "2.0")
        cal.add("calscale", "GREGORIAN")
        cal.add("method", "PUBLISH")
        cal.add("x-wr-calname", "Cairn")

        CAT_LABELS = CATEGORY_LABELS

        for ev in events:
            vevent = ICalEvent()
            uid_base = f"{ev['category']}-{ev['start']}-{ev['title']}"
            vevent.add("uid", f"{uid_base}@cairn")
            vevent.add("summary", ev["title"])

            dt_start = date.fromisoformat(ev["start"])
            vevent.add("dtstart", dt_start)
            if ev.get("end"):
                # iCal DTEND for DATE values is exclusive
                dt_end = date.fromisoformat(ev["end"]) + timedelta(days=1)
                vevent.add("dtend", dt_end)
            else:
                vevent.add("dtend", dt_start + timedelta(days=1))

            if ev.get("url"):
                vevent.add("url", request.build_absolute_uri(ev["url"]))
            cat_label = CAT_LABELS.get(ev["category"], ev["category"])
            vevent.add("categories", [str(cat_label)])
            vevent.add("dtstamp", timezone.now())
            cal.add_component(vevent)

        resp = HttpResponse(cal.to_ical(), content_type="text/calendar; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="cairn.ics"'
        return resp

    # Tokens unused for this many days are automatically revoked
    INACTIVITY_DAYS = 30

    def _authenticate(self, request):
        from accounts.models import CalendarToken

        auth = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth.startswith("Basic "):
            return None
        try:
            decoded = base64.b64decode(auth[6:]).decode("utf-8")
            email, token = decoded.split(":", 1)
        except (ValueError, UnicodeDecodeError):
            return None
        try:
            token_uuid = uuid_mod.UUID(token)
            ct = CalendarToken.objects.select_related("user").get(
                token=token_uuid, user__email=email, user__is_active=True,
            )
            # Revoke if inactive for too long
            reference_date = ct.last_used_at or ct.created_at
            if reference_date and timezone.now() - reference_date > timedelta(days=self.INACTIVITY_DAYS):
                ct.delete()
                return None
            ua = request.META.get("HTTP_USER_AGENT", "")[:255]
            CalendarToken.objects.filter(pk=ct.pk).update(
                last_used_at=timezone.now(),
                last_user_agent=ua,
            )
            return ct.user
        except (CalendarToken.DoesNotExist, ValueError):
            return None


class CalendarSubscribeView(LoginRequiredMixin, View):
    """HTMX partial: manage calendar subscription tokens."""

    def get(self, request):
        tokens = request.user.calendar_tokens.all()
        return render(request, "calendar_subscribe.html", {"tokens": tokens})

    def post(self, request):
        from accounts.models import CalendarToken

        action = request.POST.get("action")
        if action == "create":
            name = request.POST.get("name", "").strip()
            if not name:
                name = _("Calendar subscription")
            ct = CalendarToken.objects.create(user=request.user, name=name)
            tokens = request.user.calendar_tokens.all()
            return render(request, "calendar_subscribe.html", {
                "tokens": tokens,
                "new_token": ct,
            })
        elif action == "revoke":
            # Coerce to a UUID first: a malformed token_id would otherwise raise
            # ValidationError when the pk filter is evaluated (HTTP 500).
            token_id = parse_uuid(request.POST.get("token_id"))
            if token_id:
                request.user.calendar_tokens.filter(pk=token_id).delete()
        tokens = request.user.calendar_tokens.all()
        return render(request, "calendar_subscribe.html", {"tokens": tokens})


class GlobalSearchView(LoginRequiredMixin, View):
    """Return search results as JSON, grouped by category."""

    MAX_PER_CATEGORY = 5
    # Hard cap on the query length. An unbounded ?q= builds a LIKE pattern of
    # the same size: ~50k chars raises "LIKE or GLOB pattern too complex" on
    # SQLite (HTTP 500) and is an unbounded-work DoS vector on any backend.
    MAX_QUERY_LENGTH = 128

    def _scope_ids(self):
        user = self.request.user
        if user.is_superuser:
            return None
        return user.get_allowed_scope_ids()

    def _filter_scoped(self, qs):
        """Restrict a searched queryset to the user's perimeters.

        Through ``core.scoping`` so a child entity that inherits its tenancy
        from a parent row (``scope_parent_lookup``) is filtered here exactly as
        it is in its own register. The palette reaches straight into the
        database and returns titles and references : a local copy of the
        "has a scopes M2M" test would silently expose every such entity to
        every perimeter.
        """
        scope_ids = self._scope_ids()
        if scope_ids is None:
            return qs
        from core.scoping import filter_queryset_by_scopes

        return filter_queryset_by_scopes(qs, scope_ids)

    def _search_model(self, model, fields, q, url_name, icon):
        """Search a model on the given fields and return result dicts."""
        query = Q()
        for field in fields:
            query |= Q(**{f"{field}__icontains": q})
        qs = model.objects.filter(query)
        qs = self._filter_scoped(qs)
        results = []
        for obj in qs[: self.MAX_PER_CATEGORY]:
            try:
                url = reverse(url_name, kwargs={"pk": obj.pk})
            except Exception:
                url = ""
            results.append({
                "title": str(obj),
                "url": url,
                "icon": icon,
            })
        return results

    # Class attributes are evaluated at import time, so the labels must be
    # lazy: plain gettext would bake in whatever language is active when the
    # module loads, ignoring the request language.
    NAVIGATION_ENTRIES = [
        ("home", gettext_lazy("Dashboard"), "bi-grid", None),
        ("context:scope-list", gettext_lazy("Scopes"), "bi-bullseye", None),
        ("context:issue-list", gettext_lazy("Issues"), "bi-exclamation-diamond", None),
        ("context:objective-list", gettext_lazy("Objectives"), "bi-flag", None),
        ("context:stakeholder-list", gettext_lazy("Stakeholders"), "bi-people", None),
        ("context:role-list", gettext_lazy("Roles"), "bi-person-badge", None),
        ("assets:essential-asset-list", gettext_lazy("Essential assets"), "bi-gem", None),
        ("assets:support-asset-list", gettext_lazy("Support assets"), "bi-hdd-network", None),
        ("assets:supplier-list", gettext_lazy("Suppliers"), "bi-truck", None),
        ("compliance:framework-list", gettext_lazy("Frameworks"), "bi-journal-check", None),
        ("compliance:requirement-list", gettext_lazy("Requirements"), "bi-list-check", None),
        ("compliance:assessment-list", gettext_lazy("Compliance assessments"), "bi-clipboard-check", None),
        ("compliance:action-plan-list", gettext_lazy("Action plans"), "bi-card-checklist", None),
        ("risks:assessment-list", gettext_lazy("Risk assessments"), "bi-shield-exclamation", None),
        ("risks:risk-list", gettext_lazy("Risk register"), "bi-exclamation-triangle", None),
        ("risks:treatment-plan-list", gettext_lazy("Treatment plans"), "bi-bandaid", None),
        ("incidents:incident-list", gettext_lazy("Incidents"), "bi-fire", None),
        ("incidents:event-list", gettext_lazy("Security events"), "bi-broadcast", None),
        ("incidents:notification-list", gettext_lazy("Notification obligations"), "bi-hourglass-split", None),
        ("documents:policy-list", gettext_lazy("Documents"), "bi-file-earmark-text", None),
        ("documents:campaign-list", gettext_lazy("Acknowledgement campaigns"), "bi-patch-check", None),
        ("documents:acknowledge-list", gettext_lazy("To acknowledge"), "bi-pen", None),
        ("controls:control-list", gettext_lazy("Controls"), "bi-shield-check", None),
        ("controls:controltest-list", gettext_lazy("Control tests"), "bi-clipboard-pulse", None),
        ("calendar", gettext_lazy("Calendar"), "bi-calendar3", None),
        ("kanban", gettext_lazy("Tasks"), "bi-kanban", None),
        ("glossary", gettext_lazy("Glossary"), "bi-book", None),
    ]

    ACTION_ENTRIES = [
        ("risks:risk-create", gettext_lazy("New risk"), "bi-plus-circle", "risks.risk.create"),
        ("risks:assessment-create", gettext_lazy("New risk assessment"), "bi-plus-circle", "risks.assessment.create"),
        ("compliance:requirement-create", gettext_lazy("New requirement"), "bi-plus-circle", "compliance.requirement.create"),
        ("compliance:assessment-create", gettext_lazy("New compliance assessment"), "bi-plus-circle", "compliance.assessment.create"),
        ("compliance:action-plan-create", gettext_lazy("New action plan"), "bi-plus-circle", "compliance.action_plan.create"),
        ("assets:essential-asset-create", gettext_lazy("New essential asset"), "bi-plus-circle", "assets.essential_asset.create"),
        ("context:objective-create", gettext_lazy("New objective"), "bi-plus-circle", "context.objective.create"),
        ("incidents:incident-create", gettext_lazy("Declare an incident"), "bi-plus-circle", "incidents.incident.create"),
        ("incidents:event-create", gettext_lazy("Report a security event"), "bi-plus-circle", "incidents.event.create"),
        ("documents:policy-create", gettext_lazy("New document"), "bi-plus-circle", "documents.policy.create"),
        ("controls:control-create", gettext_lazy("New control"), "bi-plus-circle", "controls.control.create"),
        ("styleguide", gettext_lazy("Open styleguide"), "bi-palette", None),
    ]

    def _navigation_group(self):
        items = []
        for name, label, icon, _required in self.NAVIGATION_ENTRIES:
            try:
                items.append({"title": str(label), "url": reverse(name), "icon": icon})
            except Exception:
                continue
        return {"label": str(_("Navigation")), "icon": "bi-compass", "items": items} if items else None

    def _glossary_group(self, q):
        """The words of the glossary that answer ``q``, by any of their names.

        Someone who types the name they know (*actif*, *audit*, *DIC*) is
        shown the name the application uses for it. Names only : a word that
        merely appears in a definition would bury the records.
        """
        from core import glossary

        base = reverse("glossary")
        items = [
            {"title": row["name"], "url": f"{base}#term-{row['key']}", "icon": "bi-book"}
            for row in glossary.terms(q, deep=False)
        ] + [
            {"title": f"{row['letters']} : {row['words']}", "url": f"{base}#acronym-{row['key']}", "icon": "bi-book"}
            for row in glossary.acronyms(q, deep=False)
        ]
        if not items:
            return None
        return {"label": str(_("Glossary")), "icon": "bi-book", "items": items[: self.MAX_PER_CATEGORY]}

    def _actions_group(self, user):
        items = []
        for name, label, icon, perm in self.ACTION_ENTRIES:
            if perm and not user.has_perm(perm):
                continue
            try:
                items.append({"title": str(label), "url": reverse(name), "icon": icon})
            except Exception:
                continue
        return {"label": str(_("Actions")), "icon": "bi-lightning-charge", "items": items} if items else None

    def get(self, request):
        q = request.GET.get("q", "").strip()[: self.MAX_QUERY_LENGTH]
        if len(q) < 2:
            # Empty / short query: show navigation + actions instead of nothing.
            groups = []
            nav = self._navigation_group()
            if nav:
                groups.append(nav)
            actions = self._actions_group(request.user)
            if actions:
                groups.append(actions)
            return JsonResponse({"results": groups})

        categories = [
            {
                "label": _("Scopes"),
                "model": Scope,
                "fields": ["name", "reference", "description"],
                "url": "context:scope-detail",
                "icon": "bi-bullseye",
            },
            {
                "label": _("Sites"),
                "model": Site,
                "fields": ["name", "reference"],
                "url": "assets:site-detail",
                "icon": "bi-geo-alt",
            },
            {
                "label": _("Objectives"),
                "model": Objective,
                "fields": ["name", "reference", "description"],
                "url": "context:objective-detail",
                "icon": "bi-flag",
            },
            {
                "label": _("Issues"),
                "model": Issue,
                "fields": ["name", "reference", "description"],
                "url": "context:issue-detail",
                "icon": "bi-exclamation-diamond",
            },
            {
                "label": _("Stakeholders"),
                "model": Stakeholder,
                "fields": ["name", "reference"],
                "url": "context:stakeholder-detail",
                "icon": "bi-people",
            },
            {
                "label": _("Roles"),
                "model": Role,
                "fields": ["name", "reference", "description"],
                "url": "context:role-detail",
                "icon": "bi-person-badge",
            },
            {
                "label": _("Activities"),
                "model": Activity,
                "fields": ["name", "reference", "description"],
                "url": "context:activity-detail",
                "icon": "bi-activity",
            },
            {
                "label": _("SWOT Analyses"),
                "model": SwotAnalysis,
                "fields": ["name", "reference"],
                "url": "context:swot-detail",
                "icon": "bi-grid-3x3",
            },
            {
                "label": _("Indicators"),
                "model": Indicator,
                "fields": ["name", "reference", "description"],
                "url": "context:indicator-detail",
                "icon": "bi-speedometer2",
            },
            {
                "label": _("Essential Assets"),
                "model": EssentialAsset,
                "fields": ["name", "reference", "description"],
                "url": "assets:essential-asset-detail",
                "icon": "bi-gem",
            },
            {
                "label": _("Support Assets"),
                "model": SupportAsset,
                "fields": ["name", "reference", "description"],
                "url": "assets:support-asset-detail",
                "icon": "bi-hdd-network",
            },
            {
                "label": _("Asset Groups"),
                "model": AssetGroup,
                "fields": ["name", "reference", "description"],
                "url": "assets:group-detail",
                "icon": "bi-collection",
            },
            {
                "label": _("Suppliers"),
                "model": Supplier,
                "fields": ["name", "reference"],
                "url": "assets:supplier-detail",
                "icon": "bi-truck",
            },
            {
                "label": _("Frameworks"),
                "model": Framework,
                "fields": ["name", "reference", "description"],
                "url": "compliance:framework-detail",
                "icon": "bi-journal-check",
            },
            {
                "label": _("Requirements"),
                "model": Requirement,
                "fields": ["name", "requirement_number", "description"],
                "url": "compliance:requirement-detail",
                "icon": "bi-list-check",
            },
            {
                "label": _("Compliance Assessments"),
                "model": ComplianceAssessment,
                "fields": ["name", "reference"],
                "url": "compliance:assessment-detail",
                "icon": "bi-clipboard-check",
            },
            {
                "label": _("Action Plans"),
                "model": ComplianceActionPlan,
                "fields": ["name", "reference", "description"],
                "url": "compliance:action-plan-detail",
                "icon": "bi-card-checklist",
            },
            {
                "label": _("Risk Assessments"),
                "model": RiskAssessment,
                "fields": ["name", "reference"],
                "url": "risks:assessment-detail",
                "icon": "bi-shield-exclamation",
            },
            {
                "label": _("Risks"),
                "model": Risk,
                "fields": ["name", "reference", "description"],
                "url": "risks:risk-detail",
                "icon": "bi-radioactive",
            },
            {
                "label": _("Threats"),
                "model": Threat,
                "fields": ["name", "reference"],
                "url": "risks:threat-detail",
                "icon": "bi-bug",
            },
            {
                "label": _("Vulnerabilities"),
                "model": Vulnerability,
                "fields": ["name", "reference"],
                "url": "risks:vulnerability-detail",
                "icon": "bi-unlock",
            },
            {
                "label": _("Treatment Plans"),
                "model": RiskTreatmentPlan,
                "fields": ["name", "reference", "description"],
                "url": "risks:treatment-plan-detail",
                "icon": "bi-bandaid",
            },
            # Module 6. An incident is looked up mid-response, by whatever the
            # responder has to hand : the reference off a bridge call, or a few
            # words of the title. Both are searched, plus the summary, which is
            # where the one sentence anyone remembers usually lives.
            {
                "label": _("Incidents"),
                "model": Incident,
                "fields": ["reference", "title", "summary"],
                "url": "incidents:incident-detail",
                "icon": "bi-fire",
            },
            {
                "label": _("Security events"),
                "model": SecurityEvent,
                "fields": ["reference", "title", "description"],
                "url": "incidents:event-detail",
                "icon": "bi-broadcast",
            },
            # Module 7. A policy is looked up by its reference or its title; a
            # version by its own reference, its label or what it changed. Both
            # are gated on the read permission : the palette returns titles.
            {
                "label": _("Documents"),
                "model": Policy,
                "fields": ["reference", "title", "summary"],
                "url": "documents:policy-detail",
                "icon": "bi-file-earmark-text",
                "perm": "documents.policy.read",
            },
            {
                "label": _("Document versions"),
                "model": PolicyVersion,
                "fields": ["reference", "version_label", "change_summary", "policy__title"],
                "url": "documents:policyversion-detail",
                "icon": "bi-files",
                "perm": "documents.policy.read",
            },
            # Module 8. A control by its reference, name or description; a
            # test by its reference, name or the control it belongs to. Gated
            # on each read permission : the palette returns names.
            {
                "label": _("Controls"),
                "model": Control,
                "fields": ["reference", "name", "description"],
                "url": "controls:control-detail",
                "icon": "bi-shield-check",
                "perm": "controls.control.read",
            },
            {
                "label": _("Control tests"),
                "model": ControlTest,
                "fields": ["reference", "name", "control__reference", "control__name"],
                "url": "controls:controltest-detail",
                "icon": "bi-clipboard-pulse",
                "perm": "controls.test.read",
            },
            # Module 9. A course by its reference, title or provider; a
            # competency by its reference or name; a campaign by its
            # reference, name or course. Gated on each read permission.
            {
                "label": _("Training courses"),
                "model": TrainingCourse,
                "fields": ["reference", "title", "description", "provider"],
                "url": "training:course-detail",
                "icon": "bi-mortarboard",
                "perm": "training.course.read",
            },
            {
                "label": _("Competencies"),
                "model": Competency,
                "fields": ["reference", "name", "description"],
                "url": "training:competency-detail",
                "icon": "bi-person-badge",
                "perm": "training.competency.read",
            },
            {
                "label": _("Training campaigns"),
                "model": TrainingCampaign,
                "fields": ["reference", "name", "course__title"],
                "url": "training:campaign-detail",
                "icon": "bi-people",
                "perm": "training.campaign.read",
            },
            # Module 10. Analyses, plans, exercises and activations by their
            # reference and name, each gated on its read permission.
            {
                "label": _("Impact analyses"),
                "model": BusinessImpactAnalysis,
                "fields": ["reference", "name", "description"],
                "url": "continuity:analysis-detail",
                "icon": "bi-clipboard-pulse",
                "perm": "continuity.bia.read",
            },
            {
                "label": _("Continuity plans"),
                "model": ContinuityPlan,
                "fields": ["reference", "name", "strategy"],
                "url": "continuity:plan-detail",
                "icon": "bi-life-preserver",
                "perm": "continuity.plan.read",
            },
            {
                "label": _("Exercises"),
                "model": ContinuityExercise,
                "fields": ["reference", "name", "plan__name"],
                "url": "continuity:exercise-detail",
                "icon": "bi-stopwatch",
                "perm": "continuity.exercise.read",
            },
            {
                "label": _("Activations"),
                "model": PlanActivation,
                "fields": ["reference", "reason", "plan__name"],
                "url": "continuity:activation-detail",
                "icon": "bi-exclamation-octagon",
                "perm": "continuity.activation.read",
            },
        ]

        user = request.user
        grouped = []
        for cat in categories:
            perm = cat.get("perm")
            if perm and not (user.is_superuser or user.has_perm(perm)):
                continue
            items = self._search_model(
                cat["model"], cat["fields"], q, cat["url"], cat["icon"],
            )
            if items:
                grouped.append({
                    "label": cat["label"],
                    "icon": cat["icon"],
                    "items": items,
                })

        glossary_group = self._glossary_group(q)
        if glossary_group:
            grouped.append(glossary_group)

        return JsonResponse({"results": grouped})


class GlossaryView(LoginRequiredMixin, TemplateView):
    """The words the application uses, and what they mean (``core/glossary.py``).

    Open to every signed-in reader : it holds no record, only the vocabulary.
    A term links to its register when the reader may open it.
    """

    template_name = "glossary.html"
    MAX_QUERY_LENGTH = 128

    def get_context_data(self, **kwargs):
        from django.urls import NoReverseMatch

        from core import glossary
        from core.navigation import required_permissions

        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        query = self.request.GET.get("q", "").strip()[: self.MAX_QUERY_LENGTH]

        def register_url(url_name):
            if not url_name:
                return ""
            if not all(user.has_perm(codename) for codename in required_permissions(url_name)):
                return ""
            try:
                return reverse(url_name)
            except NoReverseMatch:
                return ""

        ctx["q"] = query
        ctx["terms"] = [
            {
                "id": f"term-{row['key']}",
                "term": row["name"],
                "definition": row["definition"],
                "also": row["also"],
                "url": register_url(row["url_name"]),
                "url_label": _("Open the register"),
            }
            for row in glossary.terms(query)
        ]
        ctx["acronyms"] = [
            {
                "id": f"acronym-{row['key']}",
                "term": row["letters"],
                "lead": row["words"],
                "definition": row["definition"],
            }
            for row in glossary.acronyms(query)
        ]
        return ctx


class StyleGuideView(LoginRequiredMixin, TemplateView):
    """Internal styleguide rendering every shared UI component in its variants.

    Used as a living visual reference and a regression checkpoint when
    components evolve. Restricted to authenticated users (the page leaks
    no business data, only design primitives).
    """

    template_name = "core/styleguide.html"

    def get_context_data(self, **kwargs):
        from core.templatetags.ui import ILLUSTRATIONS

        ctx = super().get_context_data(**kwargs)
        ctx["badge_types"] = ["approval", "severity", "risk", "status"]
        ctx["kpi_variants"] = ["accent", "success", "warning", "danger", "info", "secondary"]
        ctx["illustration_names"] = sorted(ILLUSTRATIONS.keys())
        # Sample data for the layout and content primitives (detail anatomy).
        from types import SimpleNamespace

        ctx["sg_tags"] = [
            SimpleNamespace(name="GDPR", color="#1E3A8A"),
            SimpleNamespace(name="NIS2", color="#0E7490"),
            SimpleNamespace(name=_("Pale tag"), color="#FDE68A"),
        ]
        ctx["sg_item"] = SimpleNamespace(
            reference="CAPL-17",
            name=_("Privileged access review"),
            priority="high",
            get_priority_display=lambda: _("High"),
            compliance_status="partially_compliant",
            get_compliance_status_display=lambda: _("Partially compliant"),
        )

        ctx["bulk_actions"] = [
            {"label": _("Export"), "url": "#", "variant": "secondary", "icon": "download"},
            {"label": _("Approve"), "url": "#", "variant": "success", "icon": "check-lg"},
            {"label": _("Delete"), "url": "#", "variant": "danger", "icon": "trash", "confirm": _("Confirm deletion?")},
        ]

        # Mineral components : a cut stone per default risk level, in its
        # colour, and a few pebbles.
        from risks.constants import DEFAULT_RISK_LEVELS
        from risks.views import _cell_colours

        ctx["sg_rocks"] = [
            dict(zip(("color", "ink"), _cell_colours(level["color"]), strict=True), key=f"sg-rock-{value}")
            for value, level in DEFAULT_RISK_LEVELS.items()
        ]
        ctx["sg_pebble_keys"] = [f"sg-pebble-{index}" for index in range(6)]
        # Samples for "create short, complete on the record" : what a record
        # still needs, and the first steps of a new instance. Built from the
        # real declarations, so the page shows the sentences users read.
        from context.models import Scope
        from core.completeness import Item, Report
        from core.getting_started import STEPS

        ctx["sg_completeness"] = Report(
            items=tuple(Item(requirement, met=False) for requirement in Scope.COMPLETENESS.requirements),
            gate_label=_("Validation"),
        )
        # Samples for the words : the help of a page and a list of definitions,
        # from the real glossary.
        from core import glossary

        ctx["sg_help"] = {
            "title": _("A scope says what your security work covers"),
            "body": _("The whole company, one site or one activity. Every other record is filed under a scope."),
        }
        ctx["sg_definitions"] = [
            {"term": row["name"], "definition": row["definition"], "also": row["also"], "url": "#", "url_label": _("Open the register")}
            for row in glossary.terms()[:2]
        ] + [
            {"term": row["letters"], "lead": row["words"], "definition": row["definition"]}
            for row in glossary.acronyms()[:1]
        ]
        ctx["sg_first_steps"] = {
            "steps": [
                {
                    "key": step.key, "title": step.title, "why": step.why, "icon": step.icon, "url": "#",
                    "done": index < 2, "can_act": True, "is_next": index == 2,
                }
                for index, step in enumerate(STEPS)
            ],
            "done": 2,
            "total": len(STEPS),
            "hidden": False,
        }
        return ctx
