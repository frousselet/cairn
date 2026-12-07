# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""DRF viewsets for module 9 (training), mounted at ``/api/v1/training/``.

**Three permission features** : ``training.course``, ``training.competency``
(which gives the matrix) and ``training.campaign`` (campaigns, recording,
imports and excuses with ``update``; launch and archive with ``approve``).

**A state change is a transition**, through ``/transition/`` and each model's
``transition_to(enforce_permission=True)``; a gate refusal is a 400 carrying
the model's translated reason, a refused permission a 403.

**Tenancy.** Courses, competencies and campaigns carry their own ``scopes``;
enrolments inherit through ``campaign__scopes``. A user always reads their own
enrolments, whatever their scopes and permissions (RG-TRN-16).

**Enrolments are write-once** (RG-TRN-07) : no create, update or delete route;
they change only through ``complete``, ``self-attest`` and ``excuse``.
"""

import datetime
import uuid

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Case, IntegerField, Q, Value, When
from django.utils.translation import gettext_lazy as _
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.mixins import BatchCreateMixin, HistoryAPIMixin, LifecycleAPIMixin, ScopeFilterAPIMixin
from context.models import Role, Scope
from core.lifecycle import LifecycleError, reportable
from core.scoping import filter_queryset_by_scopes
from documents.api.views import _DocumentsViewSet, _domain_response, _validation_error
from training.constants import CompetencyStatus, EnrolmentChannel, EnrolmentStatus
from training.matrix import build_matrix
from training.models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment
from training.services import import_completions

from .filters import CompetencyFilter, TrainingCampaignFilter, TrainingCourseFilter, TrainingEnrolmentFilter
from .serializers import (
    CompetencySerializer,
    TrainingCampaignListSerializer,
    TrainingCampaignSerializer,
    TrainingCourseListSerializer,
    TrainingCourseSerializer,
    TrainingEnrolmentSerializer,
    MATRIX_SCHEMA,
    matrix_payload,
)


def _scoped_for(user, qs):
    if user.is_superuser:
        return qs
    scope_ids = user.get_allowed_scope_ids()
    if scope_ids is None:
        return qs
    return filter_queryset_by_scopes(qs, scope_ids)


def _parse_date(value):
    if isinstance(value, datetime.date):
        return value
    try:
        return datetime.date.fromisoformat(str(value or "").strip())
    except ValueError:
        return None


class _TrainingViewSet(_DocumentsViewSet):
    """Module permission ``training``, created-by stamp, governed writes."""

    permission_module = "training"


class TrainingCourseViewSet(BatchCreateMixin, ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, _TrainingViewSet):
    """The training catalogue (RG-TRN-01, RG-TRN-02). Only a draft course without campaigns is deletable."""

    queryset = TrainingCourse.objects.select_related("owner", "provider_supplier").prefetch_related(
        "scopes", "tags", "requirements", "policies",
    )
    filterset_class = TrainingCourseFilter
    permission_feature = "course"
    search_fields = ["reference", "title", "description", "provider"]
    ordering_fields = ["reference", "title", "course_type", "delivery", "validity_months", "workflow_state", "created_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return TrainingCourseListSerializer
        return TrainingCourseSerializer


class CompetencyViewSet(BatchCreateMixin, ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, _TrainingViewSet):
    """Competencies (RG-TRN-03) and, per competency, the matrix (RG-TRN-14)."""

    queryset = Competency.objects.select_related("owner").prefetch_related(
        "scopes", "tags", "required_for_roles", "required_for_groups", "satisfied_by",
    )
    serializer_class = CompetencySerializer
    filterset_class = CompetencyFilter
    permission_feature = "competency"
    search_fields = ["reference", "name", "description"]
    ordering_fields = ["reference", "name", "workflow_state", "created_at"]
    custom_action_map = {**_TrainingViewSet.custom_action_map, "matrix": "read"}

    @extend_schema(responses={200: MATRIX_SCHEMA})
    @action(detail=True, methods=["get"])
    def matrix(self, request, **kwargs):
        """Per required person : status, latest valid completion and valid-until (RG-TRN-14)."""
        competency = self.get_object()
        rows = build_matrix([competency])
        return Response(matrix_payload([competency], rows))


class MatrixView(APIView):
    """The whole matrix (RG-TRN-15) over the active competencies the caller may
    read. Filters : ``scope_id``, ``role_id``, ``user_id``, ``status``."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter("scope_id", OpenApiTypes.UUID, description="Only the competencies of this scope."),
            OpenApiParameter("role_id", OpenApiTypes.UUID, description="Only the people holding this role."),
            OpenApiParameter("user_id", OpenApiTypes.UUID, description="Only this person."),
            OpenApiParameter("status", str, description="Only the cells in this state."),
        ],
        responses={200: MATRIX_SCHEMA},
    )
    def get(self, request):
        user = request.user
        if not (user.is_superuser or user.has_perm("training.competency.read")):
            raise PermissionDenied()
        competencies = reportable(_scoped_for(user, Competency.objects.all()))
        params = request.query_params
        scope_id = params.get("scope_id")
        if scope_id:
            try:
                scope = _scoped_for(user, Scope.objects.all()).filter(pk=uuid.UUID(scope_id)).first()
            except ValueError:
                scope = None
            competencies = competencies.filter(scopes=scope) if scope else competencies.none()
        role = None
        if params.get("role_id"):
            try:
                role = _scoped_for(user, Role.objects.all()).filter(pk=uuid.UUID(params["role_id"])).first()
            except ValueError:
                role = None
            if role is None:
                return Response({"role_id": [_("Unknown role.")]}, status=status.HTTP_400_BAD_REQUEST)
        wanted = params.get("status") or None
        if wanted and wanted not in CompetencyStatus.values:
            return Response({"status": [_("Unknown status.")]}, status=status.HTTP_400_BAD_REQUEST)
        person = None
        if params.get("user_id"):
            try:
                person = uuid.UUID(params["user_id"])
            except ValueError:
                return Response({"user_id": [_("Unknown user.")]}, status=status.HTTP_400_BAD_REQUEST)
        competencies = list(competencies.distinct().order_by("reference"))
        rows = build_matrix(competencies, user=person, role=role, status=wanted)
        return Response(matrix_payload(competencies, rows))


class TrainingCampaignViewSet(BatchCreateMixin, ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, _TrainingViewSet):
    """Training campaigns (RG-TRN-05, RG-TRN-06, RG-TRN-11 to RG-TRN-13)."""

    queryset = TrainingCampaign.objects.select_related("course", "trainer").prefetch_related(
        "scopes", "tags", "audience_users", "audience_groups", "audience_roles",
    )
    filterset_class = TrainingCampaignFilter
    permission_feature = "campaign"
    parser_classes = [JSONParser, FormParser, MultiPartParser]
    search_fields = ["reference", "name", "course__title", "course__reference"]
    ordering_fields = ["reference", "name", "workflow_state", "due_date", "launched_at", "closed_at", "created_at"]
    custom_action_map = {**_TrainingViewSet.custom_action_map, "add_newcomers": "update", "import_completions": "update"}

    def get_serializer_class(self):
        if self.action == "list":
            return TrainingCampaignListSerializer
        return TrainingCampaignSerializer

    @action(detail=True, methods=["post"], url_path="add-newcomers")
    def add_newcomers(self, request, **kwargs):
        """Re-resolve the audience of a running campaign (RG-TRN-05) and enrol the missing people."""
        campaign = self.get_object()
        try:
            rows = campaign.add_newcomers(request.user)
        except LifecycleError as exc:
            return _domain_response(exc)
        campaign.refresh_from_db()
        return Response({
            "added": len(rows),
            "added_user_ids": [str(row.user_id) for row in rows],
            "campaign": TrainingCampaignSerializer(campaign, context=self.get_serializer_context()).data,
        })

    @action(detail=True, methods=["post"], url_path="import")
    def import_completions(self, request, **kwargs):
        """Import completions from a CSV (RG-TRN-12, RG-TRN-13).

        Multipart ``file`` (or JSON ``csv_text``), and ``dry_run`` (default
        ``true``). Columns ``email``, ``completed_on``, optional ``score`` and
        ``result``. A dry run changes nothing and reports each line; with
        ``dry_run=false`` the pending rows of people in the audience are
        completed or failed, with the file name and SHA-256 on each.
        """
        campaign = self.get_object()
        upload = request.FILES.get("file")
        if upload is not None:
            data, name = upload.read(), upload.name
        else:
            data, name = (request.data.get("csv_text") or ""), (request.data.get("file_name") or "import.csv")
        dry_run = str(request.data.get("dry_run", "true")).lower() not in ("false", "0", "no")
        try:
            report = import_completions(
                campaign, request.user, data, file_name=name, dry_run=dry_run, channel=EnrolmentChannel.IMPORT,
            )
        except LifecycleError as exc:
            return _domain_response(exc)
        except DjangoValidationError as exc:
            raise _validation_error(exc) from exc
        return Response(report.as_dict())


class EnrolmentPermission(BasePermission):
    """Reading is open to every authenticated user, on a queryset that holds
    their own rows plus, with ``training.campaign.read``, the rows of the
    campaigns they may read. Self-attesting needs no permission (the model
    refuses anyone but the addressee). Recording and excusing need
    ``training.campaign.update``."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(view, "action", None) in ("complete", "excuse"):
            return user.is_superuser or user.has_perm("training.campaign.update")
        return True


class TrainingEnrolmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Enrolments : read, ``mine``, ``complete``, ``self-attest``, ``excuse``.
    No create, update or delete route exists (RG-TRN-07)."""

    serializer_class = TrainingEnrolmentSerializer
    permission_classes = [EnrolmentPermission]
    filterset_class = TrainingEnrolmentFilter
    search_fields = ["user__email", "user__first_name", "user__last_name", "campaign__reference", "campaign__name"]
    ordering_fields = ["status", "requested_at", "completed_on", "campaign__due_date"]
    queryset = TrainingEnrolment.objects.select_related("campaign__course", "user", "recorded_by", "excused_by")

    def _scope_readable(self, qs):
        user = self.request.user
        if user.is_superuser:
            return qs
        if not user.has_perm("training.campaign.read"):
            return qs.none()
        return _scoped_for(user, qs)

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        readable = self._scope_readable(TrainingEnrolment.objects.all()).values("pk")
        return qs.filter(Q(pk__in=readable) | Q(user=user))

    def _check_reach(self, row):
        if not self._scope_readable(TrainingEnrolment.objects.filter(pk=row.pk)).exists():
            raise PermissionDenied(_("This enrolment is outside your scopes."))

    @extend_schema(responses={200: TrainingEnrolmentSerializer(many=True)})
    @action(detail=False, methods=["get"])
    def mine(self, request, **kwargs):
        """The caller's own rows, pending first, then the most recent."""
        qs = self.filter_queryset(super().get_queryset().filter(user=request.user)).annotate(
            _pending_first=Case(
                When(status=EnrolmentStatus.PENDING, then=Value(0)), default=Value(1), output_field=IntegerField(),
            ),
        ).order_by("_pending_first", "campaign__due_date", "-requested_at")
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, **kwargs):
        """Record a completion (RG-TRN-08 to RG-TRN-10). Body : ``completed_on``
        (YYYY-MM-DD), optional ``score`` (0 to 100). A score below the course's
        pass mark records a fail. Requires ``training.campaign.update``."""
        row = self.get_object()
        self._check_reach(row)
        completed_on = _parse_date(request.data.get("completed_on"))
        score = request.data.get("score")
        try:
            score = int(score) if score not in (None, "") else None
        except (TypeError, ValueError):
            return Response({"score": [_("The score is a percentage, from 0 to 100.")]}, status=status.HTTP_400_BAD_REQUEST)
        try:
            row.complete(request.user, completed_on, score, EnrolmentChannel.API)
        except LifecycleError as exc:
            return _domain_response(exc)
        except DjangoValidationError as exc:
            raise _validation_error(exc) from exc
        row.refresh_from_db()
        return Response(self.get_serializer(row).data)

    @action(detail=True, methods=["post"], url_path="self-attest")
    def self_attest(self, request, **kwargs):
        """The addressee declares the training completed (RG-TRN-08), when the course allows it."""
        row = self.get_object()
        try:
            row.self_attest(request.user)
        except LifecycleError as exc:
            return _domain_response(exc)
        except DjangoValidationError as exc:
            raise _validation_error(exc) from exc
        row.refresh_from_db()
        return Response(self.get_serializer(row).data)

    @action(detail=True, methods=["post"])
    def excuse(self, request, **kwargs):
        """Excuse a pending row with a mandatory reason (RG-TRN-07). Body : ``{"reason": "..."}``."""
        row = self.get_object()
        self._check_reach(row)
        try:
            row.excuse(request.user, (request.data.get("reason") or "").strip())
        except LifecycleError as exc:
            return _domain_response(exc)
        except DjangoValidationError as exc:
            raise _validation_error(exc) from exc
        row.refresh_from_db()
        return Response(self.get_serializer(row).data)
