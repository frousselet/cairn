# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Views for the persistent management review workflow (ISO 27001:2022 9.3).

Kept in a dedicated module to avoid bloating reports/views.py.
"""

import logging

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.functional import cached_property
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from django.utils.translation import gettext_lazy as _l

from accounts.mixins import HistoryUrlMixin, LifecycleStepperMixin, ScopeFilterMixin
from accounts.views import PermissionRequiredMixin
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
from compliance.constants import ActionPlanStatus
from compliance.models import ComplianceActionPlan

from .constants import (
    ManagementReviewStatus,
)
from .forms import (
    DecisionPromoteForm,
    IsmsChangeCreateForm,
    IsmsChangeForm,
    ManagementReviewCommentForm,
    ManagementReviewCreateForm,
    ManagementReviewDecisionCreateForm,
    ManagementReviewDecisionForm,
    ManagementReviewModelForm,
    ManagementReviewTransitionForm,
    ParticipantFormSet,
    ParticipantSignatureForm,
)
from .management_review import (
    gather_management_review_data,
    generate_management_review_docx,
    generate_management_review_pptx,
)
from .models import (
    IsmsChange,
    ManagementReview,
    ManagementReviewComment,
    ManagementReviewDecision,
    ManagementReviewParticipant,
)
from core.scoping import get_scoped_object_or_404


log = logging.getLogger(__name__)


# ─── List ─────────────────────────────────────────────────────────────

MANAGEMENT_REVIEW_FILTER_GROUPS = [
    {"param": "status", "field": "workflow_state", "label": _l("Status"), "options": ManagementReviewStatus.choices},
]
MANAGEMENT_REVIEW_TEXT_FILTERS = [
    {"param": "title", "field": "title", "label": _l("Title")},
]
MANAGEMENT_REVIEW_COLUMNS = [
    {"key": "reference", "label": _l("Ref."), "always": True},
    {"key": "title", "label": _l("Title"), "always": True},
    {"key": "planned", "label": _l("Planned")},
    {"key": "status", "label": _l("Status")},
    {"key": "facilitator", "label": _l("Facilitator")},
    {"key": "decisions", "label": _l("Decisions"), "always": True},
]


class ManagementReviewListView(
    LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, ScopeFilterMixin, SortableListMixin, ListView,
):
    permission_required = "reports.management_review.read"
    model = ManagementReview
    template_name = "reports/management_review_list.html"
    context_object_name = "reviews"
    paginate_by = 50
    status_field = "status"
    search_fields = ["reference", "title", "description"]
    filter_groups = MANAGEMENT_REVIEW_FILTER_GROUPS
    text_filters = MANAGEMENT_REVIEW_TEXT_FILTERS
    columns = MANAGEMENT_REVIEW_COLUMNS
    sortable_fields = {
        "reference": "reference",
        "title": "title",
        "status": "workflow_state",
        "planned_date": "planned_date",
        "period_end": "period_end",
        "facilitator": "facilitator__last_name",
    }
    default_sort = "planned_date"
    default_sort_order = "desc"

    def get_queryset(self):
        qs = super().get_queryset().select_related("facilitator", "approver")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class ManagementReviewTableBodyView(
    LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, ScopeFilterMixin, SortableListMixin, ListView,
):
    permission_required = "reports.management_review.read"
    model = ManagementReview
    template_name = "reports/management_review_table_body.html"
    context_object_name = "reviews"
    paginate_by = 50
    search_fields = ["reference", "title", "description"]
    filter_groups = MANAGEMENT_REVIEW_FILTER_GROUPS
    text_filters = MANAGEMENT_REVIEW_TEXT_FILTERS
    sortable_fields = ManagementReviewListView.sortable_fields
    default_sort = "planned_date"
    default_sort_order = "desc"

    def get_queryset(self):
        qs = super().get_queryset().select_related("facilitator", "approver")
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


# ─── Documents due for review (module 7, README §1.3) ─────────────────

def documents_due_for_review(review, user):
    """Active documents whose review falls in the review period, or is
    already overdue at the review date (held, else planned).

    ``None`` when the reader may not read documents, so the card is not
    rendered at all. "Active" is read off the document lifecycle
    (``reportable()``), overdue is derived from the date (RG-DOC-12). The
    review's own scopes narrow the register when it has any; the reader's
    perimeter always applies on top.
    """
    if not (user.is_superuser or user.has_perm("documents.policy.read")):
        return None
    from django.db.models import Q

    from core.lifecycle import reportable
    from core.scoping import filter_queryset_by_scopes
    from documents.models import Policy

    review_date = review.held_date or review.planned_date
    due = Q()
    if review.period_start and review.period_end:
        due |= Q(next_review_date__gte=review.period_start, next_review_date__lte=review.period_end)
    if review_date:
        due |= Q(next_review_date__lt=review_date)
    if not due:
        return []
    qs = reportable(Policy.objects.filter(next_review_date__isnull=False)).filter(due)
    # The review's perimeter : its scopes and their sub-scopes. A document
    # filed under no scope is organisation-wide, so it stays in.
    review_scope_ids = set()
    for scope in review.scopes.all():
        review_scope_ids.add(scope.pk)
        review_scope_ids.update(child.pk for child in scope.get_descendants())
    if review_scope_ids:
        qs = qs.filter(Q(scopes__in=review_scope_ids) | Q(scopes__isnull=True)).distinct()
    if not user.is_superuser:
        allowed = user.get_allowed_scope_ids()
        if allowed is not None:
            qs = filter_queryset_by_scopes(qs, allowed)
    rows = []
    for policy in qs.select_related("owner").distinct().order_by("next_review_date", "reference"):
        rows.append({
            "policy": policy,
            "overdue_at_review": bool(review_date and policy.next_review_date < review_date),
        })
    return rows


# ─── Detail with stepper and all sections ─────────────────────────────

def training_for_review(review, user):
    """RG-TRN-20 : the *Training and awareness* card of a management review.

    Campaigns closed in the review period with their completion rate, the
    coverage of the active competencies and the people with an expired
    competency, read live. ``None`` when the reader may read neither the
    campaigns nor the competencies, so the card is not rendered. The review's
    scopes narrow the records when it has any (a record filed under no scope
    is organisation-wide and stays in); the reader's perimeter always applies.
    """
    can_campaigns = user.is_superuser or user.has_perm("training.campaign.read")
    can_competencies = user.is_superuser or user.has_perm("training.competency.read")
    if not (can_campaigns or can_competencies):
        return None
    from django.db.models import Q

    from core.lifecycle import reportable
    from core.scoping import filter_queryset_by_scopes
    from training.constants import CAMPAIGN_ARCHIVED, CAMPAIGN_CLOSED, CompetencyStatus
    from training.matrix import build_matrix
    from training.models import Competency, TrainingCampaign

    review_scope_ids = set()
    for scope in review.scopes.all():
        review_scope_ids.add(scope.pk)
        review_scope_ids.update(child.pk for child in scope.get_descendants())
    allowed = None if user.is_superuser else user.get_allowed_scope_ids()

    def narrow(qs):
        if review_scope_ids:
            qs = qs.filter(Q(scopes__in=review_scope_ids) | Q(scopes__isnull=True)).distinct()
        if allowed is not None:
            qs = filter_queryset_by_scopes(qs, allowed)
        return qs

    data = {"campaigns": None, "coverage": None, "expired_people": None}
    if can_campaigns:
        closed = TrainingCampaign.objects.filter(
            workflow_state__in=(CAMPAIGN_CLOSED, CAMPAIGN_ARCHIVED), closed_at__isnull=False,
        ).select_related("course")
        if review.period_start:
            closed = closed.filter(closed_at__date__gte=review.period_start)
        if review.period_end:
            closed = closed.filter(closed_at__date__lte=review.period_end)
        data["campaigns"] = [
            {"campaign": campaign, "rate": campaign.completion_rate, "counts": campaign.counts}
            for campaign in narrow(closed).order_by("closed_at", "reference")
        ]
    if can_competencies:
        competencies = list(narrow(reportable(Competency.objects.all())).prefetch_related(
            "required_for_roles", "required_for_groups", "satisfied_by",
        ))
        rows = build_matrix(competencies)
        cells = [cell for row in rows for cell in row.cells.values()]
        data["coverage"] = round(100 * sum(1 for c in cells if c.covered) / len(cells)) if cells else None
        data["expired_people"] = [
            row.user for row in rows
            if any(cell.status == CompetencyStatus.EXPIRED for cell in row.cells.values())
        ]
    return data


class ManagementReviewDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, HistoryUrlMixin, LifecycleStepperMixin,
    CompleteOnRecordMixin, DetailView,
):
    permission_required = "reports.management_review.read"
    lifecycle_transition_url_name = "reports:management-review-transition"
    model = ManagementReview
    template_name = "reports/management_review_detail.html"
    context_object_name = "review"
    edit_url_name = "reports:management-review-edit"
    edit_permission = "reports.management_review.update"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        review = self.object
        user = self.request.user

        if review.is_terminal_state:
            # Closed or cancelled : nothing is left to complete. What the
            # closure waits for is listed while the review is open.
            ctx["completeness"] = None

        # Aggregated data (live or snapshot)
        if review.has_snapshot:
            ctx["review_data"] = review.snapshot_data
            ctx["data_source"] = "snapshot"
        else:
            scope_ids = list(review.scopes.values_list("id", flat=True))
            try:
                ctx["review_data"] = gather_management_review_data(
                    user,
                    scope_ids=scope_ids,
                    period_start=review.period_start,
                    period_end=review.period_end,
                )
            except Exception:
                log.exception("Failed to gather live review data")
                ctx["review_data"] = None
            ctx["data_source"] = "live"

        ctx["participants"] = list(
            review.participants.select_related("user").all()
        )
        ctx["decisions"] = list(
            review.decisions.select_related("owner").all()
        )
        ctx["isms_changes"] = list(
            review.isms_changes.select_related("owner").prefetch_related("affected_documents").all()
        )
        ctx["documents_due_for_review"] = documents_due_for_review(review, user)
        ctx["training"] = training_for_review(review, user)
        ctx["comments"] = list(
            review.comments.select_related("author").order_by("-created_at")[:50]
        )
        ctx["comment_form"] = ManagementReviewCommentForm()
        ctx["transitions"] = list(
            review.transitions.select_related("performed_by").all()[:30]
        )

        return ctx


# ─── Create / Update / Delete ─────────────────────────────────────────

def _page_form_context(title, review):
    """Context of includes/page_form.html for a form opened from a review."""
    return {
        "form_title": title,
        "cancel_url": reverse("reports:management-review-detail", args=[review.pk]),
        "form_nav": "reports:management-review-list",
    }


class _ManagementReviewFormMixin:
    """The dialog of a review, and its full-page fallback."""

    template_name = "reports/management_review_page_form.html"
    modal_template_name = "reports/management_review_form_modal.html"
    modal_title_create = _l("New management review")
    modal_title_update = _l("Edit management review")
    # Planned short, completed on its page.
    land_on_record = True

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["user"] = self.request.user
        return kw


class ManagementReviewCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, _ManagementReviewFormMixin, HtmxFormMixin, CreateView,
):
    permission_required = "reports.management_review.create"
    model = ManagementReview
    form_class = ManagementReviewCreateForm
    # The Cancel of the full-page form : back to the register.
    success_url = reverse_lazy("reports:management-review-list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class ManagementReviewUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, ScopeFilterMixin, _ManagementReviewFormMixin, HtmxFormMixin,
    UpdateView,
):
    permission_required = "reports.management_review.update"
    model = ManagementReview
    form_class = ManagementReviewModelForm


class ManagementReviewParticipantsView(
    LoginRequiredMixin, PermissionRequiredMixin, View,
):
    """List the participants of a review : its rows, on one form.

    An internal participant is a user, an external one a name and a role;
    each signs the minutes from the page of the review.
    """

    permission_required = "reports.management_review.update"
    template_name = "reports/management_review_participants_form.html"

    def _render(self, request, review, formset):
        return render(request, self.template_name, {
            "review": review, "participant_formset": formset,
            **_page_form_context(_("List the participants"), review),
        })

    def get(self, request, pk):
        review = get_scoped_object_or_404(request.user, ManagementReview, pk=pk)
        return self._render(request, review, ParticipantFormSet(instance=review))

    def post(self, request, pk):
        review = get_scoped_object_or_404(request.user, ManagementReview, pk=pk)
        formset = ParticipantFormSet(request.POST, instance=review)
        if not formset.is_valid():
            return self._render(request, review, formset)
        formset.save()
        messages.success(request, _("The participants are saved."))
        return redirect(review.get_absolute_url())


class ManagementReviewDeleteView(
    LoginRequiredMixin, PermissionRequiredMixin, DeleteView,
):
    permission_required = "reports.management_review.delete"
    model = ManagementReview
    success_url = reverse_lazy("reports:management-review-list")
    template_name = "reports/management_review_confirm_delete.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("reports:management-review-detail", args=[self.object.pk])
        return ctx


# ─── Transitions ──────────────────────────────────────────────────────

class ManagementReviewTransitionView(
    LoginRequiredMixin, PermissionRequiredMixin, View,
):
    permission_required = "reports.management_review.update"

    def post(self, request, pk):
        review = get_scoped_object_or_404(request.user, ManagementReview, pk=pk)
        form = ManagementReviewTransitionForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("Invalid transition request."))
            return redirect("reports:management-review-detail", pk=pk)

        target = form.cleaned_data["target_status"]
        comment = form.cleaned_data.get("comment", "")

        # Approve permission check for closure
        if (
            target == ManagementReviewStatus.CLOSED
            and not request.user.has_perm("reports.management_review.approve")
        ):
            messages.error(request, _("You are not allowed to close this review."))
            return redirect("reports:management-review-detail", pk=pk)

        try:
            review.transition_to(target, request.user, comment=comment)
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect("reports:management-review-detail", pk=pk)

        # Auto-snapshot on closure
        if review.status == ManagementReviewStatus.CLOSED:
            scope_ids = list(review.scopes.values_list("id", flat=True))
            try:
                data = gather_management_review_data(
                    request.user,
                    scope_ids=scope_ids,
                    period_start=review.period_start,
                    period_end=review.period_end,
                )
                # Minimal JSON-safe transform: drop non-serializable fields.
                snapshot = _serialize_snapshot(data)
                review.take_snapshot(snapshot)
            except Exception:
                log.exception("Snapshot generation failed on closure")

        if review.status == ManagementReviewStatus.CLOSED:
            if review.approver_id is None:
                review.approver = request.user
                review.save(update_fields=["approver", "updated_at"])

        messages.success(request, _("Status updated."))
        return redirect("reports:management-review-detail", pk=pk)


def _serialize_snapshot(data):
    """Return a JSON-serializable dict from the gather_* output."""
    import datetime

    def _ser(value):
        if isinstance(value, (datetime.date, datetime.datetime)):
            return value.isoformat()
        if isinstance(value, dict):
            return {k: _ser(v) for k, v in value.items()}
        if isinstance(value, list):
            return [_ser(v) for v in value]
        if hasattr(value, "pk"):
            # Model instance: store a display string
            return str(value)
        return value

    out = {}
    for k, v in data.items():
        if k in ("company", "generated_by"):
            out[k] = str(v) if v else ""
        else:
            out[k] = _ser(v)
    return out


# ─── Export ───────────────────────────────────────────────────────────

class ManagementReviewExportView(
    LoginRequiredMixin, PermissionRequiredMixin, View,
):
    permission_required = "reports.management_review.read"

    def get(self, request, pk, fmt):
        review = get_scoped_object_or_404(request.user, ManagementReview, pk=pk)
        scope_ids = list(review.scopes.values_list("id", flat=True))

        try:
            if fmt == "pptx":
                filename, data = generate_management_review_pptx(
                    request.user,
                    scope_ids=scope_ids,
                    period_start=review.period_start,
                    period_end=review.period_end,
                    review=review,
                )
                ctype = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            elif fmt == "docx":
                filename, data = generate_management_review_docx(
                    request.user,
                    scope_ids=scope_ids,
                    period_start=review.period_start,
                    period_end=review.period_end,
                    review=review,
                )
                ctype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            else:
                raise Http404("Unsupported format")
        except Exception:
            log.exception("Management review export failed")
            messages.error(request, _("Export failed. Please try again."))
            return redirect("reports:management-review-detail", pk=pk)

        resp = HttpResponse(data, content_type=ctype)
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp


# ─── Comments ─────────────────────────────────────────────────────────

class ManagementReviewCommentCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, View,
):
    permission_required = "reports.management_review.update"

    def post(self, request, pk):
        review = get_scoped_object_or_404(request.user, ManagementReview, pk=pk)
        form = ManagementReviewCommentForm(request.POST)
        if form.is_valid():
            ManagementReviewComment.objects.create(
                review=review,
                author=request.user,
                content=form.cleaned_data["content"],
            )
            messages.success(request, _("Comment added."))
        else:
            messages.error(request, _("Comment could not be added."))
        return redirect("reports:management-review-detail", pk=pk)


# ─── Decisions ────────────────────────────────────────────────────────

class _DecisionFormMixin:
    """The dialog of a decision, and its full-page fallback.

    Opened from the page of its review; the decision lands on its own page,
    which lists what it still needs.
    """

    model = ManagementReviewDecision
    template_name = "reports/decision_form.html"
    modal_template_name = "reports/decision_form_modal.html"
    modal_title_create = _l("New decision")
    modal_title_update = _l("Edit decision")
    land_on_record = True

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["user"] = self.request.user
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["review"] = self.review
        if not ctx.get("is_modal"):
            ctx["cancel_url"] = self.review.get_absolute_url()
            ctx["form_nav"] = "reports:management-review-list"
        return ctx


class DecisionCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, _DecisionFormMixin, HtmxFormMixin, CreateView,
):
    permission_required = "reports.management_review.update"
    form_class = ManagementReviewDecisionCreateForm

    @cached_property
    def review(self):
        return get_scoped_object_or_404(self.request.user, ManagementReview, pk=self.kwargs["pk"])

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["review"] = self.review
        return kw

    def get_success_url(self):
        if self.object is None:
            # The page form's Cancel, before anything is saved : back to the review.
            return self.review.get_absolute_url()
        return super().get_success_url()


class DecisionUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, _DecisionFormMixin, HtmxFormMixin, UpdateView,
):
    permission_required = "reports.management_review.update"
    form_class = ManagementReviewDecisionForm

    @property
    def review(self):
        return self.object.review


class DecisionDeleteView(
    LoginRequiredMixin, PermissionRequiredMixin, DeleteView,
):
    permission_required = "reports.management_review.update"
    model = ManagementReviewDecision
    template_name = "reports/decision_confirm_delete.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("reports:management-review-detail", args=[self.object.review_id])
        return ctx

    def get_success_url(self):
        return f"/reports/management-reviews/{self.object.review_id}/"


class DecisionPromoteView(
    LoginRequiredMixin, PermissionRequiredMixin, View,
):
    permission_required = "reports.management_review.update"

    def _check_perms(self, request):
        return request.user.has_perm("compliance.action_plan.create")

    def get(self, request, pk):
        if not self._check_perms(request):
            messages.error(request, _("You lack the action plan create permission."))
            return redirect("reports:decision-detail", pk=pk)
        decision = get_scoped_object_or_404(request.user, ManagementReviewDecision, pk=pk)
        form = DecisionPromoteForm(initial={
            "name": decision.title,
            "priority": decision.priority,
            "target_date": decision.due_date,
            "gap_description": decision.description,
            "remediation_plan": decision.rationale or decision.description,
            "owner": decision.owner_id,
        })
        return render(request, "reports/decision_promote_form.html", {
            "decision": decision, "form": form,
            **_page_form_context(_("Promote decision to action plan"), decision.review),
        })

    def post(self, request, pk):
        if not self._check_perms(request):
            messages.error(request, _("You lack the action plan create permission."))
            return redirect("reports:decision-detail", pk=pk)
        decision = get_scoped_object_or_404(request.user, ManagementReviewDecision, pk=pk)
        form = DecisionPromoteForm(request.POST)
        if not form.is_valid():
            return render(request, "reports/decision_promote_form.html", {
                "decision": decision, "form": form,
                **_page_form_context(_("Promote decision to action plan"), decision.review),
            })

        cd = form.cleaned_data
        plan = ComplianceActionPlan.objects.create(
            name=cd["name"],
            description=decision.description,
            gap_description=cd["gap_description"],
            remediation_plan=cd["remediation_plan"],
            priority=cd["priority"],
            owner=cd["owner"],
            target_date=cd["target_date"],
            status=ActionPlanStatus.NEW,
            originating_review=decision.review,
            created_by=request.user,
        )
        plan.scopes.set(decision.review.scopes.all())
        decision.linked_action_plan = plan
        if decision.status == "pending":
            decision.status = "in_progress"
        decision.save(update_fields=["linked_action_plan", "status", "updated_at"])
        messages.success(
            request,
            _("Action plan %(ref)s created from decision.") % {"ref": plan.reference},
        )
        return redirect("reports:management-review-detail", pk=decision.review_id)


class DecisionDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, CompleteOnRecordMixin, DetailView,
):
    permission_required = "reports.management_review.read"
    model = ManagementReviewDecision
    template_name = "reports/decision_detail.html"
    context_object_name = "decision"
    edit_url_name = "reports:decision-edit"
    edit_permission = "reports.management_review.update"


# ─── ISMS Changes ─────────────────────────────────────────────────────

class _IsmsChangeFormMixin:
    """The dialog of an ISMS change, a row of the page of its review.

    Opened from the *ISMS changes* card; saved, it goes back to the review.
    Opened by its address, it is a page whose Cancel leads back there too.
    """

    model = IsmsChange
    template_name = "reports/isms_change_form.html"
    modal_template_name = "reports/isms_change_form_modal.html"
    modal_title_create = _l("New ISMS change")
    modal_title_update = _l("Edit ISMS change")

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["user"] = self.request.user
        return kw

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["review"] = self.review
        if not ctx.get("is_modal"):
            ctx["cancel_url"] = self.review.get_absolute_url()
            ctx["form_nav"] = "reports:management-review-list"
        return ctx

    def get_success_url(self):
        return self.review.get_absolute_url()


class IsmsChangeCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, _IsmsChangeFormMixin, HtmxFormMixin, CreateView,
):
    permission_required = "reports.management_review.update"
    form_class = IsmsChangeCreateForm

    @cached_property
    def review(self):
        return get_scoped_object_or_404(self.request.user, ManagementReview, pk=self.kwargs["pk"])

    def get_form_kwargs(self):
        kw = super().get_form_kwargs()
        kw["review"] = self.review
        return kw


class IsmsChangeUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, _IsmsChangeFormMixin, HtmxFormMixin, UpdateView,
):
    permission_required = "reports.management_review.update"
    form_class = IsmsChangeForm

    @property
    def review(self):
        return self.object.review


class IsmsChangeDeleteView(
    LoginRequiredMixin, PermissionRequiredMixin, DeleteView,
):
    permission_required = "reports.management_review.update"
    model = IsmsChange
    template_name = "reports/isms_change_confirm_delete.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("reports:management-review-detail", args=[self.object.review_id])
        return ctx

    def get_success_url(self):
        return f"/reports/management-reviews/{self.object.review_id}/"


# ─── Participant signature ────────────────────────────────────────────


class ParticipantSignatureView(LoginRequiredMixin, View):
    """Upload a graphical signature for a participant.

    Non-eIDAS qualified; the image is stored as a base64 data URI in
    ManagementReviewParticipant.signature_data and embedded in the DOCX.
    Any authenticated user can sign their own participation slot; users
    with management_review.update permission can sign on behalf of others.
    """

    def _authorized(self, request, participant):
        if request.user.has_perm("reports.management_review.update"):
            return True
        # Owner signing their own slot
        return participant.user_id == request.user.pk

    def get(self, request, pk):
        participant = get_scoped_object_or_404(request.user, ManagementReviewParticipant, pk=pk)
        if not self._authorized(request, participant):
            messages.error(request, _("You cannot sign for this participant."))
            return redirect("reports:management-review-detail", pk=participant.review_id)
        form = ParticipantSignatureForm()
        return render(request, "reports/participant_signature_form.html", {
            "participant": participant, "form": form,
        })

    def post(self, request, pk):
        import base64 as _b64
        participant = get_scoped_object_or_404(request.user, ManagementReviewParticipant, pk=pk)
        if not self._authorized(request, participant):
            messages.error(request, _("You cannot sign for this participant."))
            return redirect("reports:management-review-detail", pk=participant.review_id)

        if request.POST.get("remove"):
            participant.signature_data = ""
            participant.save(update_fields=["signature_data"])
            messages.success(request, _("Signature removed."))
            return redirect("reports:management-review-detail", pk=participant.review_id)

        form = ParticipantSignatureForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(request, "reports/participant_signature_form.html", {
                "participant": participant, "form": form,
            })

        image = form.cleaned_data["signature_image"]
        mime = image.content_type or "image/png"
        data = _b64.b64encode(image.read()).decode("ascii")
        participant.signature_data = f"data:{mime};base64,{data}"
        if not participant.attended:
            participant.attended = True
        participant.save(update_fields=["signature_data", "attended"])
        messages.success(request, _("Signature saved."))
        return redirect("reports:management-review-detail", pk=participant.review_id)

