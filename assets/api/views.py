# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import uuid

from django.db.models import Count
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from accounts.api.mixins import BatchCreateMixin, HistoryAPIMixin, LifecycleAPIMixin, restrict_serializer_relations, ScopeFilterAPIMixin
from assets.services.spof_detection import SpofDetector
from context.api.permissions import ContextPermission
from core.openapi import BOOLEAN, COUNTS, INTEGER, NULLABLE_INTEGER, STRING, SUCCESS, UUID, array, obj
from core.scoping import scoped_queryset
from assets.models import (
    AssetDependency,
    AssetGroup,
    Certificate,
    Contract,
    EssentialAsset,
    Supplier,
    SupplierContact,
    SupplierDependency,
    SiteAssetDependency,
    SiteSupplierDependency,
    SupplierSubprocessor,
    SupportAsset,
)
from .filters import (
    AssetDependencyFilter,
    AssetGroupFilter,
    CertificateFilter,
    ContractFilter,
    EssentialAssetFilter,
    SupplierDependencyFilter,
    SupplierFilter,
    SupplierSubprocessorFilter,
    SupportAssetFilter,
)
from .serializers import (
    AssetDependencySerializer,
    AssetGroupListSerializer,
    AssetGroupSerializer,
    AssetValuationSerializer,
    CertificateListSerializer,
    CertificateSerializer,
    ContractListSerializer,
    ContractSerializer,
    EssentialAssetListSerializer,
    EssentialAssetSerializer,
    SupplierContactSerializer,
    SupplierDependencySerializer,
    SupplierListSerializer,
    SupplierRequirementSerializer,
    SupplierSerializer,
    SupplierSubprocessorSerializer,
    SupportAssetListSerializer,
    SupportAssetSerializer,
)


class CreatedByMixin:
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


# The dependency kinds the SPOF detection covers, by the key of its answer.
SPOF_KINDS = (
    ("asset_dependencies", AssetDependency),
    ("supplier_dependencies", SupplierDependency),
    ("site_asset_dependencies", SiteAssetDependency),
    ("site_supplier_dependencies", SiteSupplierDependency),
)
_DIC = obj(c=NULLABLE_INTEGER, i=NULLABLE_INTEGER, d=NULLABLE_INTEGER)
SPOF_DETECTION = obj(
    required=(*(key for key, _model in SPOF_KINDS), "total_spof"),
    **{
        key: array(obj(
            required=("id", "label", "rules", "is_spof"), id=UUID, label=STRING, rules=array(STRING), is_spof=BOOLEAN,
        ))
        for key, _model in SPOF_KINDS
    },
    total_spof=INTEGER,
)
SPOF_APPLIED = obj(
    required=(*(key for key, _model in SPOF_KINDS), "total_spof", "total_changed"),
    **{
        key: obj(required=("total", "spof_count", "changed"), total=INTEGER, spof_count=INTEGER, changed=INTEGER)
        for key, _model in SPOF_KINDS
    },
    total_spof=INTEGER,
    total_changed=INTEGER,
)

class EssentialAssetViewSet(BatchCreateMixin, ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = EssentialAsset.objects.select_related("owner", "custodian").prefetch_related("scopes").all()
    filterset_class = EssentialAssetFilter
    permission_classes = [ContextPermission]
    permission_feature = "essential_asset"
    search_fields = ["reference", "name", "description"]
    ordering_fields = [
        "reference", "name", "type", "category", "workflow_state",
        "confidentiality_level", "integrity_level", "availability_level",
        "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return EssentialAssetListSerializer
        return EssentialAssetSerializer

    @extend_schema(responses={200: AssetDependencySerializer(many=True)})
    @action(detail=True, methods=["get"], url_path="supporting-assets", pagination_class=None)
    def supporting_assets(self, request, pk=None):
        asset = self.get_object()
        deps = asset.dependencies_as_essential.select_related("support_asset")
        data = AssetDependencySerializer(deps, many=True).data
        return Response(data)

    @extend_schema(responses={200: AssetDependencySerializer(many=True)})
    @action(detail=True, methods=["get"], pagination_class=None)
    def dependencies(self, request, pk=None):
        asset = self.get_object()
        deps = asset.dependencies_as_essential.all()
        return Response(AssetDependencySerializer(deps, many=True).data)

    @extend_schema(methods=["GET"], responses={200: AssetValuationSerializer(many=True)})
    @extend_schema(methods=["POST"], request=AssetValuationSerializer, responses={201: AssetValuationSerializer})
    @action(detail=True, methods=["get", "post"], pagination_class=None)
    def valuations(self, request, pk=None):
        asset = self.get_object()
        if request.method == "GET":
            vals = asset.valuations.all()
            return Response(AssetValuationSerializer(vals, many=True).data)
        # POST - create valuation + update asset DIC (RV-06)
        serializer = restrict_serializer_relations(AssetValuationSerializer(data=request.data), request.user)
        serializer.is_valid(raise_exception=True)
        valuation = serializer.save(
            essential_asset=asset,
            evaluated_by=request.user,
        )
        # Update asset DIC levels from valuation
        asset.confidentiality_level = valuation.confidentiality_level
        asset.integrity_level = valuation.integrity_level
        asset.availability_level = valuation.availability_level
        asset.save()
        return Response(
            AssetValuationSerializer(valuation).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(responses={200: obj(
        required=("total", "by_type", "by_status", "unsupported_count", "personal_data_count"),
        total=INTEGER, by_type=COUNTS, by_status=COUNTS, unsupported_count=INTEGER, personal_data_count=INTEGER,
    )})
    @action(detail=False, methods=["get"])
    def dashboard(self, request):
        qs = self.filter_queryset(self.get_queryset())
        total = qs.count()
        by_type = dict(qs.values_list("type").annotate(c=Count("id")).values_list("type", "c"))
        by_status = dict(qs.values_list("workflow_state").annotate(c=Count("id")).values_list("workflow_state", "c"))
        unsupported = qs.filter(dependencies_as_essential__isnull=True).count()
        personal_data_count = qs.filter(personal_data=True).count()
        return Response({
            "total": total,
            "by_type": by_type,
            "by_status": by_status,
            "unsupported_count": unsupported,
            "personal_data_count": personal_data_count,
        })


class SupportAssetViewSet(BatchCreateMixin, ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = SupportAsset.objects.select_related("owner", "custodian", "parent_asset").prefetch_related("scopes").all()
    filterset_class = SupportAssetFilter
    permission_classes = [ContextPermission]
    permission_feature = "support_asset"
    search_fields = ["reference", "name", "description", "hostname", "ip_address"]
    ordering_fields = [
        "reference", "name", "type", "category", "workflow_state",
        "inherited_confidentiality", "inherited_integrity",
        "inherited_availability", "end_of_life_date", "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return SupportAssetListSerializer
        return SupportAssetSerializer

    @extend_schema(responses={200: AssetDependencySerializer(many=True)})
    @action(detail=True, methods=["get"], url_path="essential-assets", pagination_class=None)
    def essential_assets(self, request, pk=None):
        asset = self.get_object()
        deps = asset.dependencies_as_support.select_related("essential_asset")
        return Response(AssetDependencySerializer(deps, many=True).data)

    @extend_schema(responses={200: AssetDependencySerializer(many=True)})
    @action(detail=True, methods=["get"], pagination_class=None)
    def dependencies(self, request, pk=None):
        asset = self.get_object()
        deps = asset.dependencies_as_support.all()
        return Response(AssetDependencySerializer(deps, many=True).data)

    @extend_schema(responses={200: obj(
        required=("inherited_confidentiality", "inherited_integrity", "inherited_availability", "sources"),
        inherited_confidentiality=NULLABLE_INTEGER,
        inherited_integrity=NULLABLE_INTEGER,
        inherited_availability=NULLABLE_INTEGER,
        sources=array(obj(
            required=("essential_asset_id", "essential_asset_reference", "essential_asset_name",
                      "confidentiality_level", "integrity_level", "availability_level"),
            essential_asset_id=UUID, essential_asset_reference=STRING, essential_asset_name=STRING,
            confidentiality_level=NULLABLE_INTEGER, integrity_level=NULLABLE_INTEGER, availability_level=NULLABLE_INTEGER,
        )),
    )})
    @action(detail=True, methods=["get"], url_path="inherited-dic")
    def inherited_dic(self, request, pk=None):
        """RV-05: DIC inheritance detail."""
        asset = self.get_object()
        deps = asset.dependencies_as_support.select_related("essential_asset")
        detail = []
        for dep in deps:
            ea = dep.essential_asset
            detail.append({
                "essential_asset_id": str(ea.id),
                "essential_asset_reference": ea.reference,
                "essential_asset_name": ea.name,
                "confidentiality_level": ea.confidentiality_level,
                "integrity_level": ea.integrity_level,
                "availability_level": ea.availability_level,
            })
        return Response({
            "inherited_confidentiality": asset.inherited_confidentiality,
            "inherited_integrity": asset.inherited_integrity,
            "inherited_availability": asset.inherited_availability,
            "sources": detail,
        })

    @extend_schema(responses={200: SupportAssetListSerializer(many=True)})
    @action(detail=True, methods=["get"], pagination_class=None)
    def children(self, request, pk=None):
        asset = self.get_object()
        children = asset.children.all()
        return Response(SupportAssetListSerializer(children, many=True).data)

    @extend_schema(responses={200: SupportAssetListSerializer(many=True)})
    @action(detail=False, methods=["get"], pagination_class=None)
    def tree(self, request):
        roots = self.filter_queryset(self.get_queryset()).filter(parent_asset__isnull=True)
        return Response(SupportAssetListSerializer(roots, many=True).data)

    @extend_schema(responses={200: SupportAssetListSerializer(many=True)})
    @action(detail=False, methods=["get"], url_path="end-of-life", pagination_class=None)
    def end_of_life(self, request):
        today = timezone.localdate()
        qs = self.filter_queryset(self.get_queryset()).filter(
            end_of_life_date__isnull=False,
            workflow_state__in=["in_stock", "deployed", "active", "under_maintenance"],
        ).order_by("end_of_life_date")
        return Response(SupportAssetListSerializer(qs, many=True).data)

    @extend_schema(responses={200: obj(
        required=("total", "by_type", "by_status", "orphan_count", "end_of_life_count"),
        total=INTEGER, by_type=COUNTS, by_status=COUNTS, orphan_count=INTEGER, end_of_life_count=INTEGER,
    )})
    @action(detail=False, methods=["get"])
    def dashboard(self, request):
        qs = self.filter_queryset(self.get_queryset())
        today = timezone.localdate()
        total = qs.count()
        by_type = dict(qs.values_list("type").annotate(c=Count("id")).values_list("type", "c"))
        by_status = dict(qs.values_list("workflow_state").annotate(c=Count("id")).values_list("workflow_state", "c"))
        orphans = qs.filter(dependencies_as_support__isnull=True).count()
        eol_count = qs.filter(
            end_of_life_date__lte=today,
            workflow_state="active",
        ).count()
        return Response({
            "total": total,
            "by_type": by_type,
            "by_status": by_status,
            "orphan_count": orphans,
            "end_of_life_count": eol_count,
        })


class AssetDependencyViewSet(ScopeFilterAPIMixin, BatchCreateMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = AssetDependency.objects.select_related(
        "essential_asset", "support_asset"
    ).all()
    serializer_class = AssetDependencySerializer
    filterset_class = AssetDependencyFilter
    permission_classes = [ContextPermission]
    permission_feature = "dependency"
    search_fields = [
        "essential_asset__reference", "essential_asset__name",
        "support_asset__reference", "support_asset__name",
    ]
    ordering_fields = ["dependency_type", "criticality", "created_at"]

    @extend_schema(responses={200: AssetDependencySerializer(many=True)})
    @action(detail=False, methods=["get"], pagination_class=None)
    def spof(self, request):
        """RS-07: list SPOF with no redundancy."""
        qs = self.filter_queryset(self.get_queryset()).filter(
            is_single_point_of_failure=True,
        )
        return Response(AssetDependencySerializer(qs, many=True).data)

    @extend_schema(methods=["GET"], request=None, responses={200: SPOF_DETECTION})
    @extend_schema(methods=["POST"], request=None, responses={200: SPOF_APPLIED})
    @action(detail=False, methods=["get", "post"], url_path="detect-spof")
    def detect_spof(self, request):
        """GET = dry-run detection, POST = detect and apply."""
        # The detection runs on the whole graph (whether a dependency is the
        # only way to an asset depends on every other one), the answer names
        # and counts the dependencies the caller reaches only.
        detector = SpofDetector()
        if request.method == "POST":
            flagged_before = {
                key: set(scoped_queryset(
                    request.user, model.objects.filter(is_single_point_of_failure=True),
                ).values_list("pk", flat=True))
                for key, model in SPOF_KINDS
            }
            detector.apply()
            results = {}
            for key, model in SPOF_KINDS:
                reachable = scoped_queryset(request.user, model.objects.all())
                flagged = set(reachable.filter(is_single_point_of_failure=True).values_list("pk", flat=True))
                results[key] = {
                    "total": reachable.count(),
                    "spof_count": len(flagged),
                    "changed": len(flagged ^ flagged_before[key]),
                }
            results["total_spof"] = sum(results[key]["spof_count"] for key, _model in SPOF_KINDS)
            results["total_changed"] = sum(results[key]["changed"] for key, _model in SPOF_KINDS)
            return Response(results)
        results = detector.detect_all()
        for key, model in SPOF_KINDS:
            ids = [entry["id"] for entry in results[key]]
            reachable = {
                str(pk) for pk in scoped_queryset(request.user, model.objects.filter(pk__in=ids)).values_list("pk", flat=True)
            }
            results[key] = [entry for entry in results[key] if str(entry["id"]) in reachable]
        results["total_spof"] = sum(entry["is_spof"] for key, _model in SPOF_KINDS for entry in results[key])
        return Response(results)

    @extend_schema(responses={200: obj(
        required=("nodes", "edges"),
        nodes=array(obj(
            required=("id", "label", "type", "subtype"),
            id=UUID, label=STRING, type={"type": "string", "enum": ["essential_asset", "support_asset"]}, subtype=STRING,
            dic=_DIC, inherited_dic=_DIC,
        )),
        edges=array(obj(
            required=("id", "source", "target", "dependency_type", "criticality", "is_spof"),
            id=UUID, source=UUID, target=UUID, dependency_type=STRING, criticality=STRING, is_spof=BOOLEAN,
        )),
    )})
    @action(detail=False, methods=["get"])
    def graph(self, request):
        """Dependency graph data for visualization."""
        deps = self.filter_queryset(self.get_queryset()).select_related(
            "essential_asset", "support_asset"
        )
        nodes = {}
        edges = []
        for dep in deps:
            ea = dep.essential_asset
            sa = dep.support_asset
            ea_id = str(ea.id)
            sa_id = str(sa.id)
            if ea_id not in nodes:
                nodes[ea_id] = {
                    "id": ea_id,
                    "label": f"{ea.reference} - {ea.name}",
                    "type": "essential_asset",
                    "subtype": ea.type,
                    "dic": {
                        "c": ea.confidentiality_level,
                        "i": ea.integrity_level,
                        "d": ea.availability_level,
                    },
                }
            if sa_id not in nodes:
                nodes[sa_id] = {
                    "id": sa_id,
                    "label": f"{sa.reference} - {sa.name}",
                    "type": "support_asset",
                    "subtype": sa.type,
                    "inherited_dic": {
                        "c": sa.inherited_confidentiality,
                        "i": sa.inherited_integrity,
                        "d": sa.inherited_availability,
                    },
                }
            edges.append({
                "id": str(dep.id),
                "source": ea_id,
                "target": sa_id,
                "dependency_type": dep.dependency_type,
                "criticality": dep.criticality,
                "is_spof": dep.is_single_point_of_failure,
            })
        return Response({
            "nodes": list(nodes.values()),
            "edges": edges,
        })


class AssetGroupViewSet(ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = AssetGroup.objects.select_related("owner").prefetch_related("scopes", "members").all()
    filterset_class = AssetGroupFilter
    permission_classes = [ContextPermission]
    permission_feature = "group"
    search_fields = ["name", "description"]
    ordering_fields = ["name", "type", "status", "created_at"]

    def get_serializer_class(self):
        if self.action == "list":
            return AssetGroupListSerializer
        return AssetGroupSerializer

    @extend_schema(methods=["GET"], responses={200: SupportAssetListSerializer(many=True)})
    @extend_schema(
        methods=["POST"],
        request={"application/json": obj(required=("asset_ids",), asset_ids=array(UUID))},
        responses={200: obj(required=("status",), status=SUCCESS)},
    )
    @action(detail=True, methods=["get", "post"], pagination_class=None)
    def members(self, request, pk=None):
        group = self.get_object()
        if request.method == "GET":
            members = group.members.all()
            return Response(SupportAssetListSerializer(members, many=True).data)
        # POST - add members : only support assets the caller may reach.
        asset_ids = request.data.get("asset_ids", [])
        if not isinstance(asset_ids, list):
            raise ValidationError({"asset_ids": ["Expected a list of support asset identifiers."]})
        wanted = set()
        for value in asset_ids:
            try:
                wanted.add(uuid.UUID(str(value)))
            except ValueError:
                raise ValidationError({"asset_ids": [f"{value} is not a support asset identifier."]}) from None
        members = list(scoped_queryset(request.user, SupportAsset.objects.filter(pk__in=wanted)))
        unknown = sorted(str(pk) for pk in wanted - {asset.pk for asset in members})
        if unknown:
            raise ValidationError({"asset_ids": [f"Unknown support asset : {pk}" for pk in unknown]})
        group.members.add(*members)
        return Response({"status": "success"})

    @extend_schema(parameters=[OpenApiParameter("asset_id", OpenApiTypes.UUID, OpenApiParameter.PATH, description="The support asset to take out of the group.")])
    @action(
        detail=True,
        methods=["delete"],
        url_path="members/(?P<asset_id>[^/.]+)",
    )
    def remove_member(self, request, pk=None, asset_id=None):
        group = self.get_object()
        group.members.remove(asset_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SupplierViewSet(BatchCreateMixin, ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Supplier.objects.select_related("owner").prefetch_related("scopes").all()
    filterset_class = SupplierFilter
    permission_classes = [ContextPermission]
    permission_feature = "supplier"
    search_fields = ["reference", "name", "description", "contact_name", "contact_email"]
    ordering_fields = [
        "reference", "name", "type", "criticality", "status",
        "contract_end_date", "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return SupplierListSerializer
        return SupplierSerializer

    @action(detail=True, methods=["post"], url_path="archive")
    def archive(self, request, pk=None):
        supplier = self.get_object()
        supplier.status = "archived"
        supplier.save(update_fields=["status"])
        return Response(SupplierSerializer(supplier).data)

    @extend_schema(methods=["GET"], responses={200: SupplierRequirementSerializer(many=True)})
    @extend_schema(methods=["POST"], request=SupplierRequirementSerializer, responses={201: SupplierRequirementSerializer})
    @action(detail=True, methods=["get", "post"], pagination_class=None)
    def requirements(self, request, pk=None):
        supplier = self.get_object()
        if request.method == "GET":
            reqs = supplier.requirements.select_related("requirement", "verified_by")
            return Response(SupplierRequirementSerializer(reqs, many=True).data)
        serializer = restrict_serializer_relations(SupplierRequirementSerializer(data=request.data), request.user)
        serializer.is_valid(raise_exception=True)
        serializer.save(supplier=supplier)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(methods=["GET"], responses={200: SupplierContactSerializer(many=True)})
    @extend_schema(methods=["POST"], request=SupplierContactSerializer, responses={201: SupplierContactSerializer})
    @action(detail=True, methods=["get", "post"], pagination_class=None)
    def contacts(self, request, pk=None):
        supplier = self.get_object()
        if request.method == "GET":
            return Response(SupplierContactSerializer(supplier.contacts.all(), many=True).data)
        serializer = restrict_serializer_relations(SupplierContactSerializer(data=request.data), request.user)
        serializer.is_valid(raise_exception=True)
        serializer.save(supplier=supplier)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(methods=["GET"], responses={200: SupplierSubprocessorSerializer(many=True)})
    @extend_schema(methods=["POST"], request=SupplierSubprocessorSerializer, responses={201: SupplierSubprocessorSerializer})
    @action(detail=True, methods=["get", "post"], pagination_class=None)
    def subprocessors(self, request, pk=None):
        """Sub-processing engagements where this supplier is the délégataire."""
        supplier = self.get_object()
        if request.method == "GET":
            sp = supplier.subprocessors.select_related("subprocessor")
            return Response(SupplierSubprocessorSerializer(sp, many=True).data)
        serializer = restrict_serializer_relations(SupplierSubprocessorSerializer(data=request.data), request.user)
        serializer.is_valid(raise_exception=True)
        serializer.save(supplier=supplier, created_by=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: SupplierListSerializer(many=True)})
    @action(detail=True, methods=["get"], pagination_class=None)
    def subsidiaries(self, request, pk=None):
        """Suppliers that are subsidiaries (filiales) of this supplier."""
        supplier = self.get_object()
        subs = supplier.subsidiaries.all()
        return Response(SupplierListSerializer(subs, many=True).data)

    @extend_schema(responses={200: obj(
        required=("total", "by_type", "by_status", "by_criticality"),
        total=INTEGER, by_type=COUNTS, by_status=COUNTS, by_criticality=COUNTS,
    )})
    @action(detail=False, methods=["get"])
    def dashboard(self, request):
        qs = self.filter_queryset(self.get_queryset())
        total = qs.count()
        by_type = dict(qs.values_list("type").annotate(c=Count("id")).values_list("type", "c"))
        by_status = dict(qs.values_list("status").annotate(c=Count("id")).values_list("status", "c"))
        by_criticality = dict(qs.values_list("criticality").annotate(c=Count("id")).values_list("criticality", "c"))
        return Response({
            "total": total,
            "by_type": by_type,
            "by_status": by_status,
            "by_criticality": by_criticality,
        })


class SupplierContactViewSet(ScopeFilterAPIMixin, viewsets.ModelViewSet):
    queryset = SupplierContact.objects.select_related("supplier").all()
    serializer_class = SupplierContactSerializer
    permission_classes = [ContextPermission]
    permission_feature = "supplier"
    filterset_fields = ["supplier", "role"]
    search_fields = ["name", "profession", "service", "email", "phone", "role"]
    ordering_fields = ["name", "created_at"]


class SupplierDependencyViewSet(ScopeFilterAPIMixin, BatchCreateMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = SupplierDependency.objects.select_related(
        "support_asset", "supplier"
    ).all()
    serializer_class = SupplierDependencySerializer
    filterset_class = SupplierDependencyFilter
    permission_classes = [ContextPermission]
    permission_feature = "supplier_dependency"
    search_fields = [
        "support_asset__reference", "support_asset__name",
        "supplier__reference", "supplier__name",
    ]
    ordering_fields = ["dependency_type", "criticality", "created_at"]


class SupplierSubprocessorViewSet(ScopeFilterAPIMixin, BatchCreateMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = SupplierSubprocessor.objects.select_related(
        "supplier", "subprocessor"
    ).all()
    serializer_class = SupplierSubprocessorSerializer
    filterset_class = SupplierSubprocessorFilter
    permission_classes = [ContextPermission]
    permission_feature = "supplier"
    search_fields = [
        "reference", "purpose",
        "supplier__reference", "supplier__name",
        "subprocessor__reference", "subprocessor__name",
    ]
    ordering_fields = ["criticality", "status", "start_date", "created_at"]


class ContractViewSet(BatchCreateMixin, ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Contract.objects.prefetch_related(
        "scopes", "suppliers", "clients"
    ).all()
    filterset_class = ContractFilter
    permission_classes = [ContextPermission]
    permission_feature = "contract"
    search_fields = ["reference", "label", "notes"]
    ordering_fields = [
        "reference", "label", "workflow_state", "start_date", "end_date", "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return ContractListSerializer
        return ContractSerializer


class CertificateViewSet(BatchCreateMixin, ScopeFilterAPIMixin, LifecycleAPIMixin, HistoryAPIMixin, CreatedByMixin, viewsets.ModelViewSet):
    queryset = Certificate.objects.select_related("framework").prefetch_related(
        "scopes", "sites"
    ).all()
    filterset_class = CertificateFilter
    permission_classes = [ContextPermission]
    permission_feature = "certificate"
    search_fields = [
        "reference", "label", "issuer", "certificate_number", "notes",
        "framework__name", "framework__short_name",
    ]
    ordering_fields = [
        "reference", "label", "issuer",
        "issue_date", "expiry_date", "workflow_state", "created_at",
    ]

    def get_serializer_class(self):
        if self.action == "list":
            return CertificateListSerializer
        return CertificateSerializer
