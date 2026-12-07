# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import uuid

from django.db.models import Prefetch
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.api.mixins import BatchCreateMixin, HistoryAPIMixin, LifecycleAPIMixin, restrict_serializer_relations, ScopeFilterAPIMixin
from compliance.constants import ActionPlanStatus
from compliance.models import (
    ActionPlanComment,
    ComplianceActionPlan,
    ComplianceAssessment,
    AssessmentResult,
    Finding,
    Framework,
    Requirement,
    RequirementMapping,
    Section,
)
from core.openapi import COUNTS, DATE, INTEGER, NUMBER, STRING, UUID, array, obj, ref
from core.scoping import get_scoped_object_or_404
from core.transition_messages import transition_error_detail
from .filters import (
    ComplianceActionPlanFilter,
    ComplianceAssessmentFilter,
    FindingFilter,
    FrameworkFilter,
    RequirementFilter,
    RequirementMappingFilter,
    SectionFilter,
)
from .permissions import CompliancePermission
from .serializers import (
    ActionPlanCommentCreateSerializer,
    ActionPlanCommentSerializer,
    ActionPlanTransitionHistorySerializer,
    ActionPlanTransitionSerializer,
    AssessmentResultSerializer,
    ComplianceActionPlanListSerializer,
    ComplianceActionPlanSerializer,
    ComplianceAssessmentListSerializer,
    ComplianceAssessmentSerializer,
    FindingListSerializer,
    FindingSerializer,
    FrameworkListSerializer,
    FrameworkSerializer,
    RequirementListSerializer,
    RequirementMappingSerializer,
    RequirementSerializer,
    SectionSerializer,
)



#: ``GET /api/v1/compliance/action-plans/kanban/`` : the plans of each status.
ACTION_PLAN_KANBAN = obj(
    required=[choice.value for choice in ActionPlanStatus],
    **{choice.value: array(ref("ComplianceActionPlanList")) for choice in ActionPlanStatus},
)

class CreatedByMixin:
    """Automatically set created_by on creation."""

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class FrameworkViewSet(
    ScopeFilterAPIMixin,
    LifecycleAPIMixin,
    HistoryAPIMixin,
    CreatedByMixin,
    viewsets.ModelViewSet,
):
    queryset = Framework.objects.prefetch_related("scopes").select_related("owner").all()
    filterset_class = FrameworkFilter
    permission_classes = [CompliancePermission]
    search_fields = ["reference", "name", "short_name", "description"]
    ordering_fields = [
        "reference", "name", "type", "category", "compliance_level",
        "status", "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return FrameworkListSerializer
        return FrameworkSerializer

    @extend_schema(
        parameters=[OpenApiParameter("days", OpenApiTypes.INT, description="Days covered, 2 to 366 (30 by default).")],
        responses={200: obj(
            required=("days", "current", "points"),
            days=INTEGER,
            current=NUMBER,
            points=array(obj(required=("date", "value", "frameworks"), date=DATE, value=NUMBER, frameworks=INTEGER)),
        )},
    )
    @action(detail=False, methods=["get"], url_path="overall-trend")
    def overall_trend(self, request):
        """The overall compliance on each recorded day of the last ``days`` (30).

        Averaged over the active frameworks the caller reaches, from the daily
        snapshots : a day with no snapshot has no point.
        """
        from compliance.services import (
            TREND_DAYS,
            active_frameworks_for_scoring,
            overall_compliance_trend,
            overall_compliance_rate,
        )

        try:
            days = int(request.query_params.get("days", TREND_DAYS))
        except (TypeError, ValueError):
            return Response({"days": ["Expected an integer."]}, status=status.HTTP_400_BAD_REQUEST)
        days = max(2, min(366, days))
        frameworks = list(active_frameworks_for_scoring(self.get_queryset()))
        points = overall_compliance_trend(frameworks, days=days)
        return Response({
            "days": days,
            "current": overall_compliance_rate(self.get_queryset()),
            "points": [
                {"date": p["date"].isoformat(), "value": p["value"], "frameworks": p["frameworks"]}
                for p in points
            ],
        })

    @extend_schema(responses={200: obj(
        required=("compliance_level", "sections", "by_status", "total_requirements"),
        compliance_level=NUMBER,
        sections=array(obj(
            required=("id", "reference", "name", "compliance_level"),
            id=UUID, reference=STRING, name=STRING, compliance_level=NUMBER,
        )),
        by_status=COUNTS,
        total_requirements=INTEGER,
    )})
    @action(detail=True, methods=["get"])
    def compliance_summary(self, request, pk=None):
        """Compliance summary by section and status."""
        framework = self.get_object()
        sections = framework.sections.filter(parent_section__isnull=True)
        section_data = []
        for s in sections:
            section_data.append({
                "id": str(s.id),
                "reference": s.reference,
                "name": s.name,
                "compliance_level": float(s.compliance_level),
            })
        reqs = framework.requirements.filter(is_applicable=True)
        by_status = {}
        for req in reqs.values("compliance_status"):
            st = req["compliance_status"]
            by_status[st] = by_status.get(st, 0) + 1
        return Response({
            "compliance_level": float(framework.compliance_level),
            "sections": section_data,
            "by_status": by_status,
            "total_requirements": reqs.count(),
        })


class SectionViewSet(BatchCreateMixin, ScopeFilterAPIMixin, viewsets.ModelViewSet):
    queryset = Section.objects.select_related("framework", "parent_section").all()
    serializer_class = SectionSerializer
    filterset_class = SectionFilter
    permission_classes = [CompliancePermission]
    permission_feature = "section"
    scope_parent_lookup = "framework__scopes"
    search_fields = ["reference", "name"]
    ordering_fields = ["reference", "order", "name"]

    @extend_schema(responses={200: SectionSerializer(many=True)})
    @action(detail=True, methods=["get"], pagination_class=None)
    def children(self, request, pk=None):
        section = self.get_object()
        children = section.children.all()
        serializer = SectionSerializer(children, many=True)
        return Response(serializer.data)

    @extend_schema(
        parameters=[OpenApiParameter("framework_id", OpenApiTypes.UUID, required=True, description="The framework whose sections are listed.")],
        responses={200: SectionSerializer(many=True)},
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def tree(self, request):
        """Full section tree for a framework."""
        framework_id = request.query_params.get("framework_id")
        if not framework_id:
            return Response(
                {"detail": "framework_id query param is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            framework_id = uuid.UUID(str(framework_id))
        except ValueError:
            return Response(
                {"detail": "framework_id must be a UUID."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # A framework out of the caller's scopes answers as an unknown one.
        framework = get_scoped_object_or_404(request.user, Framework, pk=framework_id)
        roots = framework.sections.filter(parent_section__isnull=True).order_by("order")
        serializer = SectionSerializer(roots, many=True)
        return Response(serializer.data)


class RequirementViewSet(
    BatchCreateMixin,
    ScopeFilterAPIMixin,
    LifecycleAPIMixin,
    HistoryAPIMixin,
    CreatedByMixin,
    viewsets.ModelViewSet,
):
    scope_parent_lookup = "framework__scopes"
    queryset = Requirement.objects.select_related(
        "framework", "section", "owner"
    ).all()
    filterset_class = RequirementFilter
    permission_classes = [CompliancePermission]
    search_fields = ["reference", "name", "description"]
    ordering_fields = [
        "reference", "name", "type", "compliance_status",
        "compliance_level", "priority", "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return RequirementListSerializer
        return RequirementSerializer

    @action(detail=True, methods=["patch"])
    def assess(self, request, pk=None):
        """Quick compliance assessment for a single requirement."""
        requirement = self.get_object()
        serializer = restrict_serializer_relations(RequirementSerializer(
            requirement, data=request.data, partial=True
        ), request.user)
        serializer.is_valid(raise_exception=True)
        allowed_fields = {
            "compliance_status", "compliance_level",
            "compliance_evidence", "compliance_finding",
        }
        update_data = {
            k: v for k, v in serializer.validated_data.items()
            if k in allowed_fields
        }
        update_data["last_assessment_date"] = timezone.localdate()
        update_data["last_assessed_by"] = request.user
        for attr, value in update_data.items():
            setattr(requirement, attr, value)
        requirement.save()
        # Trigger recalculation up the chain. recalculate_compliance walks
        # down a branch but not up it, so we must climb to the root section
        # of the affected requirement to keep ancestor sections accurate
        # (CAIRN-REQ-04).
        if requirement.section:
            root = requirement.section
            while root.parent_section_id:
                root = root.parent_section
            root.recalculate_compliance()
        requirement.framework.recalculate_compliance()
        return Response(RequirementSerializer(requirement).data)


class ComplianceAssessmentViewSet(
    ScopeFilterAPIMixin,
    LifecycleAPIMixin,
    HistoryAPIMixin,
    CreatedByMixin,
    viewsets.ModelViewSet,
):
    queryset = ComplianceAssessment.objects.select_related(
        "assessor",
    ).prefetch_related("scopes", "frameworks").all()
    filterset_class = ComplianceAssessmentFilter
    permission_classes = [CompliancePermission]
    permission_feature = "assessment"
    search_fields = ["name", "description"]
    ordering_fields = ["name", "assessment_start_date", "overall_compliance_level", "workflow_state", "created_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return ComplianceAssessmentListSerializer
        return ComplianceAssessmentSerializer

    @extend_schema(
        request={"application/json": obj(required=("status",), status=STRING)},
        responses={200: ComplianceAssessmentSerializer},
    )
    @action(detail=True, methods=["post"], url_path="transition")
    def transition(self, request, pk=None):
        """Advance the assessment to the next status in the workflow."""
        assessment = self.get_object()
        new_status = request.data.get("status")
        if not new_status:
            return Response(
                {"detail": "status field is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            # The journal of the assessment names who moved it.
            assessment.transition_to(new_status, request.user)
        except ValueError as e:
            return Response(
                {"detail": transition_error_detail(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # When closing, propagate results to requirements and frameworks
        # via the canonical recalculate_counts pipeline. That pipeline keeps
        # NOT_ASSESSED results from clobbering previously-evaluated
        # requirement states (QA report CAIRN-ASM-03), and respects the
        # cross-assessment fallback rules for NOT_APPLICABLE / EVALUATED.
        if new_status == "closed":
            assessment.recalculate_counts()
            if assessment.assessment_end_date:
                Framework.objects.filter(
                    pk__in=assessment.frameworks.values_list("pk", flat=True)
                ).update(last_assessment_date=assessment.assessment_end_date)
        return Response(ComplianceAssessmentSerializer(assessment).data)

    @extend_schema(responses={200: obj(
        required=(
            "overall_compliance_level", "total_requirements", "compliant_count", "major_non_conformity_count",
            "minor_non_conformity_count", "observation_count", "improvement_opportunity_count", "strength_count",
            "not_assessed_count",
        ),
        overall_compliance_level=NUMBER,
        total_requirements=INTEGER,
        compliant_count=INTEGER,
        major_non_conformity_count=INTEGER,
        minor_non_conformity_count=INTEGER,
        observation_count=INTEGER,
        improvement_opportunity_count=INTEGER,
        strength_count=INTEGER,
        not_assessed_count=INTEGER,
    )})
    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        """Assessment summary with KPIs."""
        assessment = self.get_object()
        return Response({
            "overall_compliance_level": float(assessment.overall_compliance_level),
            "total_requirements": assessment.total_requirements,
            "compliant_count": assessment.compliant_count,
            "major_non_conformity_count": assessment.major_non_conformity_count,
            "minor_non_conformity_count": assessment.minor_non_conformity_count,
            "observation_count": assessment.observation_count,
            "improvement_opportunity_count": assessment.improvement_opportunity_count,
            "strength_count": assessment.strength_count,
            "not_assessed_count": assessment.not_assessed_count,
        })


class AssessmentResultViewSet(ScopeFilterAPIMixin, viewsets.ModelViewSet):
    serializer_class = AssessmentResultSerializer
    permission_classes = [CompliancePermission]
    permission_feature = "assessment"
    scope_parent_lookup = "assessment__scopes"
    scope_parent = (ComplianceAssessment, "assessment_pk")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # the OpenAPI schema (core/openapi.py)
            return AssessmentResult.objects.none()
        return AssessmentResult.objects.filter(
            assessment_id=self.kwargs["assessment_pk"]
        ).select_related("requirement")

    def perform_create(self, serializer):
        serializer.save(
            assessment_id=self.kwargs["assessment_pk"],
            assessed_by=self.request.user,
            assessed_at=timezone.now(),
        )
        # Recalculate assessment counts
        assessment = ComplianceAssessment.objects.get(
            pk=self.kwargs["assessment_pk"]
        )
        assessment.recalculate_counts()

    def perform_update(self, serializer):
        serializer.save()
        assessment = ComplianceAssessment.objects.get(
            pk=self.kwargs["assessment_pk"]
        )
        assessment.recalculate_counts()


class FindingViewSet(ScopeFilterAPIMixin, viewsets.ModelViewSet):
    serializer_class = FindingSerializer
    filterset_class = FindingFilter
    permission_classes = [CompliancePermission]
    permission_feature = "finding"
    scope_parent_lookup = "assessment__scopes"
    scope_parent = (ComplianceAssessment, "assessment_pk")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # the OpenAPI schema (core/openapi.py)
            return Finding.objects.none()
        return Finding.objects.filter(
            assessment_id=self.kwargs["assessment_pk"]
        ).select_related("assessor").prefetch_related("requirements")

    def get_serializer_class(self):
        if self.action == "list":
            return FindingListSerializer
        return FindingSerializer

    def perform_create(self, serializer):
        serializer.save(
            assessment_id=self.kwargs["assessment_pk"],
            assessor=self.request.user,
            created_by=self.request.user,
        )

    def perform_update(self, serializer):
        serializer.save()


class RequirementMappingViewSet(ScopeFilterAPIMixin, viewsets.ModelViewSet):
    scope_parent_lookup = "source_requirement__framework__scopes"
    queryset = RequirementMapping.objects.select_related(
        "source_requirement__framework",
        "target_requirement__framework",
    ).all()
    serializer_class = RequirementMappingSerializer
    filterset_class = RequirementMappingFilter
    permission_classes = [CompliancePermission]
    permission_feature = "mapping"
    search_fields = ["description", "justification"]
    ordering_fields = ["mapping_type", "created_at"]

    def perform_create(self, serializer):
        mapping = serializer.save(created_by=self.request.user)
        # RM-02 / RM-03: auto-create inverse mapping
        inverse_type = None
        if mapping.mapping_type == "equivalent":
            inverse_type = "equivalent"
        elif mapping.mapping_type == "includes":
            inverse_type = "included_by"
        elif mapping.mapping_type == "included_by":
            inverse_type = "includes"

        if inverse_type:
            RequirementMapping.objects.get_or_create(
                source_requirement=mapping.target_requirement,
                target_requirement=mapping.source_requirement,
                defaults={
                    "mapping_type": inverse_type,
                    "coverage_level": mapping.coverage_level,
                    "description": mapping.description,
                    "justification": mapping.justification,
                    "created_by": self.request.user,
                },
            )


class ComplianceActionPlanViewSet(
    ScopeFilterAPIMixin,
    LifecycleAPIMixin,
    HistoryAPIMixin,
    CreatedByMixin,
    viewsets.ModelViewSet,
):
    queryset = ComplianceActionPlan.objects.select_related(
        "owner",
    ).prefetch_related("scopes", "risks", "findings", "assignees").all()
    filterset_class = ComplianceActionPlanFilter
    permission_classes = [CompliancePermission]
    permission_feature = "action_plan"
    search_fields = ["reference", "name", "description"]
    ordering_fields = [
        "reference", "name", "priority", "target_date",
        "progress_percentage", "workflow_state", "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return ComplianceActionPlanListSerializer
        return ComplianceActionPlanSerializer

    @extend_schema(request=ActionPlanTransitionSerializer, responses={200: ComplianceActionPlanSerializer})
    @action(detail=True, methods=["post"], url_path="transition")
    def transition(self, request, pk=None):
        """Perform a status transition on an action plan."""
        action_plan = self.get_object()
        serializer = ActionPlanTransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            action_plan.transition_to(
                serializer.validated_data["status"],
                request.user,
                serializer.validated_data.get("comment", ""),
            )
        except ValueError as e:
            return Response({"detail": transition_error_detail(e)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ComplianceActionPlanSerializer(action_plan).data)

    @extend_schema(responses={200: ActionPlanTransitionHistorySerializer(many=True)})
    @action(detail=True, methods=["get"], url_path="transitions", pagination_class=None)
    def transitions(self, request, pk=None):
        """Get transition history for an action plan."""
        action_plan = self.get_object()
        qs = action_plan.transitions.all()
        serializer = ActionPlanTransitionHistorySerializer(qs, many=True)
        return Response(serializer.data)

    @extend_schema(responses={200: ACTION_PLAN_KANBAN})
    @action(detail=False, methods=["get"])
    def kanban(self, request):
        """Get action plans grouped by status for kanban view."""
        qs = self.filter_queryset(self.get_queryset())
        result = {}
        for status_choice in ActionPlanStatus:
            plans = qs.filter(workflow_state=status_choice.value)
            result[status_choice.value] = ComplianceActionPlanListSerializer(plans, many=True).data
        return Response(result)

    @extend_schema(responses={200: obj(
        required=("total", "by_status", "by_priority", "overdue"),
        total=INTEGER, by_status=COUNTS, by_priority=COUNTS, overdue=INTEGER,
    )})
    @action(detail=False, methods=["get"])
    def dashboard(self, request):
        """Action plans dashboard KPIs."""
        qs = self.filter_queryset(self.get_queryset())
        total = qs.count()
        by_status = {}
        for item in qs.values("workflow_state"):
            st = item["workflow_state"]
            by_status[st] = by_status.get(st, 0) + 1
        by_priority = {}
        for item in qs.values("priority"):
            p = item["priority"]
            by_priority[p] = by_priority.get(p, 0) + 1
        overdue = qs.filter(
            target_date__lt=timezone.localdate()
        ).exclude(workflow_state__in=[ActionPlanStatus.CLOSED, ActionPlanStatus.CANCELLED]).count()
        return Response({
            "total": total,
            "by_status": by_status,
            "by_priority": by_priority,
            "overdue": overdue,
        })

    @extend_schema(methods=["GET"], responses={200: ActionPlanCommentSerializer(many=True)})
    @extend_schema(methods=["POST"], request=ActionPlanCommentCreateSerializer, responses={201: ActionPlanCommentSerializer})
    @action(detail=True, methods=["get", "post"], url_path="comments", pagination_class=None)
    def comments(self, request, pk=None):
        """List or create comments on an action plan."""
        action_plan = self.get_object()

        if request.method == "GET":
            qs = (
                action_plan.comments.filter(parent__isnull=True)
                .select_related("author")
                .prefetch_related(
                    Prefetch(
                        "replies",
                        queryset=ActionPlanComment.objects.select_related("author"),
                    )
                )
            )
            serializer = ActionPlanCommentSerializer(qs, many=True)
            return Response(serializer.data)

        # POST
        serializer = ActionPlanCommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        parent = None
        parent_id = serializer.validated_data.get("parent")
        if parent_id:
            try:
                parent = ActionPlanComment.objects.get(
                    pk=parent_id, action_plan=action_plan
                )
            except ActionPlanComment.DoesNotExist:
                return Response(
                    {"detail": "Parent comment not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            if parent.parent_id is not None:
                parent = parent.parent

        comment = ActionPlanComment.objects.create(
            action_plan=action_plan,
            author=request.user,
            content=serializer.validated_data["content"],
            parent=parent,
        )
        return Response(
            ActionPlanCommentSerializer(comment).data,
            status=status.HTTP_201_CREATED,
        )
