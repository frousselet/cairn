# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.api.mixins import BatchCreateMixin, HistoryAPIMixin, LifecycleAPIMixin, restrict_serializer_relations, ScopeFilterAPIMixin
from context.models import (
    Activity,
    Indicator,
    IndicatorMeasurement,
    Issue,
    Objective,
    Responsibility,
    Role,
    Scope,
    Site,
    Stakeholder,
    StakeholderExpectation,
    StakeholderFeedback,
    SwotAnalysis,
    SwotItem,
    SwotStrategy,
    Tag,
)
from .filters import (
    ActivityFilter,
    IndicatorFilter,
    IssueFilter,
    ObjectiveFilter,
    RoleFilter,
    ScopeFilter,
    SiteFilter,
    StakeholderFilter,
    SwotAnalysisFilter,
)
from .permissions import ContextPermission
from .serializers import (
    ActivitySerializer,
    IndicatorListSerializer,
    IndicatorMeasurementSerializer,
    IndicatorSerializer,
    IssueSerializer,
    ObjectiveSerializer,
    ResponsibilitySerializer,
    RoleListSerializer,
    RoleSerializer,
    ScopeSerializer,
    SiteSerializer,
    StakeholderExpectationSerializer,
    StakeholderFeedbackSerializer,
    StakeholderListSerializer,
    StakeholderSerializer,
    SwotAnalysisListSerializer,
    SwotAnalysisSerializer,
    SwotItemSerializer,
    SwotStrategySerializer,
    TagSerializer,
)
from core.openapi import COUNTS, INTEGER, NUMBER, STRING, UUID, array, obj
from core.scoping import get_scoped_object_or_404


class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [ContextPermission]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]


class CreatedByMixin:
    """Automatically set created_by on creation."""

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class ScopeViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Scope.objects.select_related("parent_scope").all()
    serializer_class = ScopeSerializer
    filterset_class = ScopeFilter
    permission_classes = [ContextPermission]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "version", "workflow_state", "created_at", "effective_date"]

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        scope = self.get_object()
        from core.lifecycle import LifecycleError
        from core.transition_messages import transition_error_detail

        try:
            scope.transition_to("archived", request.user)
        except LifecycleError as exc:
            return Response({"detail": transition_error_detail(exc)}, status=400)
        return Response(ScopeSerializer(scope).data)


class SiteViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Site.objects.select_related("parent_site").all()
    serializer_class = SiteSerializer
    filterset_class = SiteFilter
    permission_classes = [ContextPermission]
    search_fields = ["name", "description", "address"]
    ordering_fields = ["name", "type", "workflow_state", "created_at"]


class IssueViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Issue.objects.prefetch_related("scopes").all()
    serializer_class = IssueSerializer
    filterset_class = IssueFilter
    permission_classes = [ContextPermission]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "type", "impact_level", "status", "created_at"]


class StakeholderViewSet(BatchCreateMixin, ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Stakeholder.objects.prefetch_related("scopes", "expectations").all()
    filterset_class = StakeholderFilter
    permission_classes = [ContextPermission]
    search_fields = ["name", "description", "contact_name"]
    ordering_fields = ["name", "type", "influence_level", "interest_level", "created_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return StakeholderListSerializer
        return StakeholderSerializer

    @extend_schema(responses={200: array(obj(
        required=("id", "name", "influence_level", "interest_level"),
        id=UUID, name=STRING, influence_level=STRING, interest_level=STRING,
    ))})
    @action(detail=False, methods=["get"], pagination_class=None)
    def matrix(self, request):
        """Matrice influence/intérêt."""
        qs = self.filter_queryset(self.get_queryset())
        data = qs.values("id", "name", "influence_level", "interest_level")
        return Response(list(data))


class StakeholderExpectationViewSet(ScopeFilterAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    serializer_class = StakeholderExpectationSerializer
    permission_classes = [ContextPermission]
    scope_parent = (Stakeholder, "stakeholder_pk")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # the OpenAPI schema (core/openapi.py)
            return StakeholderExpectation.objects.none()
        return StakeholderExpectation.objects.filter(
            stakeholder_id=self.kwargs["stakeholder_pk"]
        )

    def perform_create(self, serializer):
        serializer.save(stakeholder_id=self.kwargs["stakeholder_pk"])


class ObjectiveViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Objective.objects.select_related("owner", "parent_objective").prefetch_related("scopes").all()
    serializer_class = ObjectiveSerializer
    filterset_class = ObjectiveFilter
    permission_classes = [ContextPermission]
    search_fields = ["reference", "name", "description"]
    ordering_fields = [
        "reference", "name", "category", "status", "progress_percentage",
        "target_date", "created_at",
    ]

    @extend_schema(responses={200: ObjectiveSerializer(many=True)})
    @action(detail=True, methods=["get"], pagination_class=None)
    def children(self, request, pk=None):
        obj = self.get_object()
        children = obj.children.all()
        serializer = ObjectiveSerializer(children, many=True)
        return Response(serializer.data)

    @extend_schema(responses={200: ObjectiveSerializer(many=True)})
    @action(detail=False, methods=["get"], pagination_class=None)
    def tree(self, request):
        """Arborescence complète (racines uniquement)."""
        roots = self.filter_queryset(self.get_queryset()).filter(parent_objective__isnull=True)
        serializer = ObjectiveSerializer(roots, many=True)
        return Response(serializer.data)

    @extend_schema(responses={200: obj(
        required=("total", "by_status", "average_progress"), total=INTEGER, by_status=COUNTS, average_progress=NUMBER,
    )})
    @action(detail=False, methods=["get"])
    def dashboard(self, request):
        qs = self.filter_queryset(self.get_queryset())
        total = qs.count()
        by_status = {}
        for obj in qs.values("status").order_by("status"):
            by_status[obj["status"]] = by_status.get(obj["status"], 0) + 1
        avg_progress = qs.exclude(progress_percentage__isnull=True).values_list(
            "progress_percentage", flat=True
        )
        avg = sum(avg_progress) / len(avg_progress) if avg_progress else 0
        return Response({
            "total": total,
            "by_status": by_status,
            "average_progress": round(avg, 1),
        })


class SwotAnalysisViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = SwotAnalysis.objects.select_related("validated_by").prefetch_related("scopes", "items", "strategies").all()
    filterset_class = SwotAnalysisFilter
    permission_classes = [ContextPermission]
    permission_feature = "swot"
    search_fields = ["name", "description"]
    ordering_fields = ["name", "analysis_date", "workflow_state", "created_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return SwotAnalysisListSerializer
        return SwotAnalysisSerializer

    @action(detail=True, methods=["post"])
    def validate(self, request, pk=None):
        analysis = self.get_object()
        analysis.validated_by = request.user
        analysis.validated_at = timezone.now()
        analysis.workflow_state = "validated"
        analysis.save()
        return Response(SwotAnalysisSerializer(analysis).data)


class SwotItemViewSet(ScopeFilterAPIMixin, viewsets.ModelViewSet):
    serializer_class = SwotItemSerializer
    permission_classes = [ContextPermission]
    scope_parent = (SwotAnalysis, "analysis_pk")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # the OpenAPI schema (core/openapi.py)
            return SwotItem.objects.none()
        return SwotItem.objects.filter(
            swot_analysis_id=self.kwargs["analysis_pk"]
        )

    def perform_create(self, serializer):
        serializer.save(swot_analysis_id=self.kwargs["analysis_pk"])

    @action(detail=False, methods=["patch"])
    def reorder(self, request, analysis_pk=None):
        """Réordonner les éléments: body = {"items": [{"id": "...", "order": 1}, ...]}"""
        items_data = request.data.get("items", [])
        for item_data in items_data:
            SwotItem.objects.filter(
                id=item_data["id"], swot_analysis_id=analysis_pk
            ).update(order=item_data["order"])
        return Response({"status": "success"})


class SwotStrategyViewSet(ScopeFilterAPIMixin, viewsets.ModelViewSet):
    serializer_class = SwotStrategySerializer
    permission_classes = [ContextPermission]
    scope_parent = (SwotAnalysis, "analysis_pk")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # the OpenAPI schema (core/openapi.py)
            return SwotStrategy.objects.none()
        return SwotStrategy.objects.filter(
            swot_analysis_id=self.kwargs["analysis_pk"]
        )

    def perform_create(self, serializer):
        serializer.save(swot_analysis_id=self.kwargs["analysis_pk"])

    @action(detail=False, methods=["patch"])
    def reorder(self, request, analysis_pk=None):
        strategies_data = request.data.get("strategies", [])
        for s_data in strategies_data:
            SwotStrategy.objects.filter(
                id=s_data["id"], swot_analysis_id=analysis_pk
            ).update(order=s_data["order"])
        return Response({"status": "success"})


class RoleViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Role.objects.prefetch_related(
        "scopes", "assigned_users", "responsibilities"
    ).all()
    filterset_class = RoleFilter
    permission_classes = [ContextPermission]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "type", "status", "created_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return RoleListSerializer
        return RoleSerializer

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        role = self.get_object()
        user_id = request.data.get("user_id")
        if not user_id:
            return Response(
                {"detail": "user_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        role.assigned_users.add(user_id)
        return Response(RoleSerializer(role).data)

    @extend_schema(parameters=[OpenApiParameter("user_id", OpenApiTypes.UUID, OpenApiParameter.PATH, description="The user to unassign from the role.")])
    @action(detail=True, methods=["delete"], url_path="assign/(?P<user_id>[^/.]+)")
    def unassign(self, request, pk=None, user_id=None):
        role = self.get_object()
        role.assigned_users.remove(user_id)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses={200: array(obj(
        required=("role_id", "role_name", "alert"), role_id=UUID, role_name=STRING, alert=STRING,
    ))})
    @action(detail=False, methods=["get"], url_path="compliance-check", pagination_class=None)
    def compliance_check(self, request):
        """RS-06: rôles obligatoires non pourvus."""
        qs = self.filter_queryset(self.get_queryset()).filter(is_mandatory=True)
        alerts = []
        for role in qs:
            if not role.assigned_users.exists():
                alerts.append({
                    "role_id": str(role.id),
                    "role_name": role.name,
                    "alert": "Rôle obligatoire sans utilisateur affecté",
                })
        return Response(alerts)


class ResponsibilityViewSet(ScopeFilterAPIMixin, viewsets.ModelViewSet):
    serializer_class = ResponsibilitySerializer
    permission_classes = [ContextPermission]
    scope_parent = (Role, "role_pk")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # the OpenAPI schema (core/openapi.py)
            return Responsibility.objects.none()
        return Responsibility.objects.filter(role_id=self.kwargs["role_pk"])

    def _send_role_back_to_draft(self):
        """Changing a role's responsibilities sends the role back to draft."""
        self.parent_record.send_back_to_draft()

    def perform_create(self, serializer):
        serializer.save(role_id=self.kwargs["role_pk"])
        self._send_role_back_to_draft()

    def perform_update(self, serializer):
        serializer.save()
        self._send_role_back_to_draft()

    def perform_destroy(self, instance):
        instance.delete()
        self._send_role_back_to_draft()


class ActivityViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Activity.objects.select_related("owner", "parent_activity").prefetch_related("scopes").all()
    serializer_class = ActivitySerializer
    filterset_class = ActivityFilter
    permission_classes = [ContextPermission]
    search_fields = ["reference", "name", "description"]
    ordering_fields = ["reference", "name", "type", "criticality", "status", "created_at"]

    @extend_schema(responses={200: ActivitySerializer(many=True)})
    @action(detail=True, methods=["get"], pagination_class=None)
    def children(self, request, pk=None):
        activity = self.get_object()
        children = activity.children.all()
        serializer = ActivitySerializer(children, many=True)
        return Response(serializer.data)

    @extend_schema(responses={200: ActivitySerializer(many=True)})
    @action(detail=False, methods=["get"], pagination_class=None)
    def tree(self, request):
        roots = self.filter_queryset(self.get_queryset()).filter(parent_activity__isnull=True)
        serializer = ActivitySerializer(roots, many=True)
        return Response(serializer.data)


class IndicatorViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Indicator.objects.prefetch_related("scopes", "measurements").all()
    filterset_class = IndicatorFilter
    permission_classes = [ContextPermission]
    search_fields = ["reference", "name", "description"]
    ordering_fields = [
        "reference", "name", "indicator_type", "format",
        "status", "collection_method", "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return IndicatorListSerializer
        return IndicatorSerializer

    def perform_create(self, serializer):
        indicator = serializer.save(created_by=self.request.user)
        # For internal indicators, trigger first measurement
        if indicator.is_internal:
            value = indicator.compute_internal_value()
            if value is not None:
                indicator.record_measurement(
                    value=value,
                    recorded_by=self.request.user,
                    notes="Initial measurement (automatic).",
                )

    @action(detail=True, methods=["post"])
    def record(self, request, pk=None):
        """Record a new measurement via API."""
        indicator = self.get_object()
        serializer = restrict_serializer_relations(IndicatorMeasurementSerializer(data=request.data), request.user)
        serializer.is_valid(raise_exception=True)
        indicator.record_measurement(
            value=serializer.validated_data["value"],
            recorded_by=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(
            IndicatorSerializer(indicator).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def refresh(self, request, pk=None):
        """Refresh an internal indicator's value."""
        indicator = self.get_object()
        if not indicator.is_internal:
            return Response(
                {"detail": "This indicator is not an internal indicator."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        value = indicator.compute_internal_value()
        if value is not None:
            indicator.record_measurement(
                value=value,
                recorded_by=request.user,
                notes="API refresh.",
            )
            return Response(IndicatorSerializer(indicator).data)
        return Response(
            {"detail": "Could not compute the indicator value."},
            status=status.HTTP_400_BAD_REQUEST,
        )


class IndicatorMeasurementViewSet(ScopeFilterAPIMixin, viewsets.ModelViewSet):
    serializer_class = IndicatorMeasurementSerializer
    permission_classes = [ContextPermission]
    scope_parent = (Indicator, "indicator_pk")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # the OpenAPI schema (core/openapi.py)
            return IndicatorMeasurement.objects.none()
        return IndicatorMeasurement.objects.filter(
            indicator_id=self.kwargs["indicator_pk"]
        )

    def perform_create(self, serializer):
        indicator = self.parent_record
        measurement = serializer.save(
            indicator=indicator,
            recorded_by=self.request.user,
        )
        indicator.current_value = measurement.value
        indicator.save(update_fields=["current_value", "updated_at"])


class StakeholderFeedbackViewSet(ScopeFilterAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = StakeholderFeedback.objects.select_related("stakeholder").all()
    serializer_class = StakeholderFeedbackSerializer
    permission_classes = [ContextPermission]
    permission_feature = "stakeholder_feedback"
    search_fields = ["subject", "content"]
    ordering_fields = ["received_date", "severity", "status", "created_at"]
