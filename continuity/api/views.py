# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""DRF viewsets for module 10 (business continuity), mounted at
``/api/v1/continuity/`` (README §5).

Rules stated once for the whole file :

**Four permission features.** ``continuity.bia`` governs analyses and their
entries, ``continuity.plan`` plans and their steps, ``continuity.exercise``
exercises (raising a finding needs ``approve``), ``continuity.activation``
activations and their log (README §4). An entry or a step is part of its
parent : adding or removing one asks for ``update`` on the parent's feature,
as on the web page.

**A state change is a transition.** No view writes ``workflow_state``. The
``/transition/`` endpoint comes from ``LifecycleAPIMixin`` and runs the
model's ``transition_to(enforce_permission=True)``, so the gates and side
effects hold here as on the stepper. An activation is declared by ``POST``
through ``continuity.services.activate_plan`` (RG-BCM-16).

**Tenancy.** Analyses and plans carry their own ``scopes``; the other records
inherit through ``scope_parent_lookup`` (RG-BCM-21), which
``ScopeFilterAPIMixin`` resolves. Out-of-scope rows are 404.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from django.utils.translation import gettext_lazy as _
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.api.mixins import HistoryAPIMixin, LifecycleAPIMixin, ScopeFilterAPIMixin
from accounts.api.permissions import ModulePermission
from compliance.constants import FindingType
from core.openapi import STRING, UUID, obj
from continuity.models import (
    BiaEntry,
    BusinessImpactAnalysis,
    ContinuityExercise,
    ContinuityPlan,
    PlanActivation,
    RecoveryStep,
)
from continuity.services import activate_plan, add_log_entry
from core.lifecycle import LifecycleError, LifecycleProtectedError, TransitionNotAllowedError
from core.scoping import scoped_queryset
from core.transition_messages import transition_error_detail

from .filters import (
    BiaEntryFilter,
    BusinessImpactAnalysisFilter,
    ContinuityExerciseFilter,
    ContinuityPlanFilter,
    PlanActivationFilter,
    RecoveryStepFilter,
)
from .serializers import (
    ActivationLogEntrySerializer,
    BiaEntrySerializer,
    BusinessImpactAnalysisListSerializer,
    BusinessImpactAnalysisSerializer,
    ContinuityExerciseListSerializer,
    ContinuityExerciseSerializer,
    ContinuityPlanListSerializer,
    ContinuityPlanSerializer,
    PlanActivationSerializer,
    RecoveryStepSerializer,
)

#: RG-BCM-15 : a partial or failed exercise is a nonconformity or an observation.
RAISABLE_FINDING_TYPES = (
    FindingType.MAJOR_NON_CONFORMITY,
    FindingType.MINOR_NON_CONFORMITY,
    FindingType.OBSERVATION,
)


class Conflict(APIException):
    """409 : the payload is fine, the register refuses the write."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = _("This element cannot be changed in its current lifecycle state.")
    default_code = "conflict"


def _validation_error(exc):
    if hasattr(exc, "message_dict"):
        return serializers.ValidationError(exc.message_dict)
    return serializers.ValidationError({"non_field_errors": list(exc.messages)})


def _domain_error(exc):
    """403 for a refused permission, 400 with the model's reason otherwise."""
    if isinstance(exc, TransitionNotAllowedError):
        return PermissionDenied(transition_error_detail(exc))
    return serializers.ValidationError({"non_field_errors": [transition_error_detail(exc)]})


class _ContinuityViewSet(viewsets.ModelViewSet):
    """The shared base : module permission, created-by stamp, governed writes."""

    permission_classes = [IsAuthenticated, ModulePermission]
    permission_module = "continuity"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    custom_action_map = {"transition": "update", "history": "read"}
    stamps_creator = True

    def _guarded_save(self, serializer, **kwargs):
        try:
            return serializer.save(**kwargs)
        except DjangoValidationError as exc:
            raise _validation_error(exc) from exc
        except LifecycleError as exc:
            raise _domain_error(exc) from exc

    def perform_create(self, serializer):
        if self.stamps_creator:
            self._guarded_save(serializer, created_by=self.request.user)
        else:
            self._guarded_save(serializer)

    def perform_update(self, serializer):
        self._guarded_save(serializer)

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except LifecycleProtectedError as exc:
            # Never `str(exc)` in a response body (CodeQL py/stack-trace-exposure).
            raise Conflict(_("This element cannot be deleted in its current lifecycle state.")) from exc
        except ProtectedError as exc:
            raise Conflict(_("This element is still referenced and cannot be deleted.")) from exc
        except DjangoValidationError as exc:
            raise _validation_error(exc) from exc


#: An entry or a step is part of its parent : every write asks for ``update``.
_CHILD_ACTIONS = {"create": "update", "update": "update", "partial_update": "update", "destroy": "update"}


# --- Business impact analysis ------------------------------------------------


class BusinessImpactAnalysisViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, _ContinuityViewSet):
    """The impact analyses (RG-BCM-01 to -06). Validating one writes the
    figures of its essential assets and supersedes the previous one."""

    queryset = (
        BusinessImpactAnalysis.objects.select_related("owner")
        .prefetch_related("scopes", "tags")
        .annotate(entry_count=Count("entries", distinct=True))
        # An aggregated queryset drops Meta.ordering : restate it for stable pages.
        .order_by("reference")
    )
    filterset_class = BusinessImpactAnalysisFilter
    permission_feature = "bia"
    search_fields = ["reference", "name", "description"]
    ordering_fields = ["reference", "name", "workflow_state", "validated_at", "created_at", "updated_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return BusinessImpactAnalysisListSerializer
        return BusinessImpactAnalysisSerializer


class BiaEntryViewSet(ScopeFilterAPIMixin, _ContinuityViewSet):
    """The entries of the analyses; written while their analysis is a draft
    (RG-BCM-04)."""

    queryset = BiaEntry.objects.select_related("analysis", "activity", "essential_asset").prefetch_related(
        "support_assets", "suppliers", "sites",
    ).order_by("analysis__reference", "order", "created_at")
    serializer_class = BiaEntrySerializer
    filterset_class = BiaEntryFilter
    permission_feature = "bia"
    custom_action_map = _CHILD_ACTIONS
    stamps_creator = False
    search_fields = ["activity__name", "essential_asset__name", "notes"]
    ordering_fields = ["order", "mtd_hours", "rto_hours", "rpo_hours", "created_at"]


# --- Continuity plan ---------------------------------------------------------


class ContinuityPlanViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, _ContinuityViewSet):
    """The plans (RG-BCM-07 to -11), with their feasibility (RG-BCM-10)."""

    queryset = (
        ContinuityPlan.objects.select_related("owner", "document")
        .prefetch_related(
            "scopes", "tags", "activities", "essential_assets", "support_assets", "sites", "requirements",
            "steps__owner_role",
        )
        .order_by("reference")
    )
    filterset_class = ContinuityPlanFilter
    permission_feature = "plan"
    search_fields = ["reference", "name", "strategy", "activation_criteria"]
    ordering_fields = [
        "reference", "name", "plan_type", "workflow_state", "next_exercise_due", "approved_at", "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return ContinuityPlanListSerializer
        return ContinuityPlanSerializer


class RecoveryStepViewSet(ScopeFilterAPIMixin, _ContinuityViewSet):
    """The ordered steps of the plans; written while their plan is a draft
    (RG-BCM-08)."""

    queryset = RecoveryStep.objects.select_related("plan", "owner_role").order_by(
        "plan__reference", "order", "created_at",
    )
    serializer_class = RecoveryStepSerializer
    filterset_class = RecoveryStepFilter
    permission_feature = "plan"
    custom_action_map = _CHILD_ACTIONS
    stamps_creator = False
    search_fields = ["title", "description"]
    ordering_fields = ["order", "target_minutes", "created_at"]


# --- Exercise ----------------------------------------------------------------


class ContinuityExerciseViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, _ContinuityViewSet):
    """The exercises of the active plans (RG-BCM-12 to -15)."""

    queryset = (
        ContinuityExercise.objects.select_related("plan", "facilitator")
        .prefetch_related("participants", "tags", "findings")
        .order_by("-scheduled_on", "reference")
    )
    filterset_class = ContinuityExerciseFilter
    permission_feature = "exercise"
    search_fields = ["reference", "name", "scenario", "lessons_learned", "plan__reference", "plan__name"]
    ordering_fields = ["reference", "name", "scheduled_on", "conducted_on", "outcome", "workflow_state"]
    custom_action_map = {**_ContinuityViewSet.custom_action_map, "raise_finding": "approve"}

    def get_serializer_class(self):
        if self.action == "list":
            return ContinuityExerciseListSerializer
        return ContinuityExerciseSerializer

    @action(detail=True, methods=["post"], url_path="raise-finding")
    def raise_finding(self, request, **kwargs):
        """Raise a finding from a validated partial or failed exercise (RG-BCM-15).

        Body : ``{"finding_type": "major_nc" | "minor_nc" | "observation",
        "recommendation": "..."}``. Creates one finding with source
        ``continuity_exercise``, linked to the exercise, its lessons learned as
        the description. Offered once per exercise. Requires
        ``continuity.exercise.approve``.
        """
        exercise = self.get_object()
        finding_type = (request.data.get("finding_type") or "").strip()
        if finding_type not in RAISABLE_FINDING_TYPES:
            raise serializers.ValidationError({
                "finding_type": [_("Choose a valid finding type : major_nc, minor_nc or observation.")],
            })
        try:
            finding = exercise.raise_finding(request.user, finding_type, request.data.get("recommendation") or "")
        except LifecycleError as exc:
            raise _domain_error(exc) from exc
        except DjangoValidationError as exc:
            raise _validation_error(exc) from exc
        from compliance.api.serializers import FindingSerializer

        return Response(
            FindingSerializer(finding, context=self.get_serializer_context()).data, status=status.HTTP_201_CREATED,
        )


# --- Activation --------------------------------------------------------------


class PlanActivationViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, mixins.CreateModelMixin,
                            mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """The activations of the plans (RG-BCM-16 to -19). Declared by ``POST``,
    stood down through ``/transition/`` (comment required); never edited or
    deleted. The log is read and appended at ``/log/``."""

    queryset = PlanActivation.objects.select_related(
        "plan", "incident", "activated_by", "stood_down_by",
    ).prefetch_related("tags").order_by("-activated_at", "reference")
    serializer_class = PlanActivationSerializer
    filterset_class = PlanActivationFilter
    permission_classes = [IsAuthenticated, ModulePermission]
    permission_module = "continuity"
    permission_feature = "activation"
    custom_action_map = {"transition": "update", "history": "read"}
    search_fields = ["reference", "reason", "plan__reference", "plan__name"]
    ordering_fields = ["reference", "activated_at", "stood_down_at", "workflow_state"]

    def create(self, request, *args, **kwargs):
        """Declare an activation : ``{"plan": "<uuid>", "reason": "...",
        "incident": "<uuid>"}`` (incident optional). The plan must be active
        and not already activated."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            activation = activate_plan(data["plan"], request.user, data.get("reason"), incident=data.get("incident"))
        except LifecycleError as exc:
            raise _domain_error(exc) from exc
        activation = self.get_queryset().get(pk=activation.pk)
        return Response(self.get_serializer(activation).data, status=status.HTTP_201_CREATED)

    @extend_schema(methods=["GET"], responses={200: ActivationLogEntrySerializer(many=True)})
    @extend_schema(
        methods=["POST"],
        request={"application/json": obj(required=("text",), text=STRING, step_id={**UUID, "nullable": True})},
        responses={201: ActivationLogEntrySerializer},
    )
    @action(detail=True, methods=["get", "post"], url_path="log", pagination_class=None)
    def log(self, request, **kwargs):
        """GET : the log, oldest first. POST : append an entry
        (``{"text": "...", "step_id": "<uuid>"}``; a step marks it reached,
        once). The log is write-once (RG-BCM-17)."""
        activation = self.get_object()
        if request.method == "POST":
            step = None
            step_id = request.data.get("step_id")
            if step_id:
                step = scoped_queryset(request.user, RecoveryStep.objects.filter(plan_id=activation.plan_id)).filter(
                    pk=step_id,
                ).first() if _is_uuid(step_id) else None
                if step is None:
                    raise serializers.ValidationError({"step_id": [_("This step belongs to another plan.")]})
            try:
                entry = add_log_entry(activation, request.user, request.data.get("text") or "", step=step)
            except LifecycleError as exc:
                raise _domain_error(exc) from exc
            return Response(ActivationLogEntrySerializer(entry).data, status=status.HTTP_201_CREATED)
        entries = activation.log_entries.select_related("author", "step").order_by("logged_at", "id")
        return Response(ActivationLogEntrySerializer(entries, many=True).data)


def _is_uuid(value):
    import uuid

    try:
        uuid.UUID(str(value))
    except ValueError:
        return False
    return True
