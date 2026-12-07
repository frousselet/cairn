# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.contrib.auth import authenticate
from django.utils import timezone
from django.utils.translation import gettext as _
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from core.openapi import BOOLEAN, FREE_OBJECT, INTEGER, STRING, SUCCESS, UUID, array, envelope, obj, ref
from accounts.api.filters import AccessLogFilter, PermissionFilter, UserFilter
from accounts.api.permissions import ModulePermission
from accounts.api.serializers import (
    AccessLogSerializer,
    CompanySettingsSerializer,
    GroupSerializer,
    LoginSerializer,
    MeSerializer,
    PermissionSerializer,
    SavedFilterSerializer,
    UserCreateSerializer,
    UserDetailSerializer,
    UserListSerializer,
)
from accounts.constants import AccessEventType
from accounts.models import AccessLog, CompanySettings, Group, Notification, Permission, SavedFilter, User


# ── Auth API Views ──────────────────────────────────────────

class LoginAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        request=LoginSerializer,
        responses={
            200: envelope(obj(
                required=("access_token", "refresh_token", "user"),
                access_token=STRING, refresh_token=STRING,
                user=obj(id=STRING, email=STRING, display_name=STRING, language=STRING,
                         theme_preference=STRING, permissions=array(STRING)),
            )),
            401: OpenApiResponse(description="Wrong email or password."),
            403: OpenApiResponse(description="The account is locked after failed attempts."),
        },
        description="A JWT pair for an email and a password (an account that signs in through single sign-on has none).",
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        user = authenticate(request, username=email, password=password)
        if user is not None:
            refresh = RefreshToken.for_user(user)
            # Log via signal fires from authenticate, but we need to
            # manually fire login signal for session-less JWT
            AccessLog.objects.create(
                user=user,
                email_attempted=email,
                event_type=AccessEventType.LOGIN_SUCCESS,
                ip_address=_get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
            user.reset_failed_attempts()

            permissions = sorted(
                Permission.objects.filter(groups__users=user).values_list("codename", flat=True).distinct()
            )
            return Response({
                "status": "success",
                "data": {
                    "access_token": str(refresh.access_token),
                    "refresh_token": str(refresh),
                    "user": {
                        "id": str(user.id),
                        "email": user.email,
                        "display_name": user.display_name,
                        "language": user.language,
                        "theme_preference": user.theme_preference,
                        "permissions": permissions,
                    },
                },
            })
        else:
            # Determine error type
            try:
                u = User.objects.get(email__iexact=email)
                if u.is_locked:
                    return Response({
                        "status": "error",
                        "error": {
                            "code": "ACCOUNT_LOCKED",
                            "message": "Le compte est temporairement verrouillé.",
                            "details": {
                                "locked_until": u.locked_until.isoformat() if u.locked_until else None,
                            },
                        },
                    }, status=status.HTTP_403_FORBIDDEN)
            except User.DoesNotExist:
                pass

            return Response({
                "status": "error",
                "error": {
                    "code": "AUTHENTICATION_FAILED",
                    "message": "Email ou mot de passe invalide.",
                },
            }, status=status.HTTP_401_UNAUTHORIZED)


class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request={"application/json": obj(refresh_token=STRING)},
        responses={200: obj(required=("status",), status=SUCCESS)},
        description="Revoke the refresh token given, and record the sign-out.",
    )
    def post(self, request):
        try:
            refresh_token = request.data.get("refresh_token")
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()
        except Exception:
            pass

        AccessLog.objects.create(
            user=request.user,
            email_attempted=request.user.email,
            event_type=AccessEventType.LOGOUT,
            ip_address=_get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response({"status": "success"})


class MeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MeSerializer)
    def get(self, request):
        serializer = MeSerializer(request.user)
        return Response({"status": "success", "data": serializer.data})

    @extend_schema(request=MeSerializer, responses=MeSerializer)
    def patch(self, request):
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"status": "success", "data": serializer.data})


class ModuleCompletenessAPIView(APIView):
    """How complete each module is for the authenticated user, least complete first.

    Each entry gives the module, the number of complete records out of all the
    records the user may reach in its registers (archived ones left out), the
    number held back by a blocking requirement and the first blocking actions
    with their record. The same figures as the dashboard's *Completeness by
    module* widget and the ``get_module_completeness`` MCP tool.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: obj(required=("modules",), modules=array(FREE_OBJECT))})
    def get(self, request):
        from core.module_completeness import module_completeness

        return Response({"modules": module_completeness(request.user)})


class DashboardLayoutAPIView(APIView):
    """Read and update the authenticated user's configurable dashboard layout.

    GET returns the resolved layout (every registered widget exactly once, in
    the user's order, with sizes clamped to each widget's allowed set) plus the
    catalogue of available widgets. PUT replaces the layout; the payload is
    sanitised against the widget registry so it can never be corrupted.
    """

    permission_classes = [IsAuthenticated]

    def _catalogue(self):
        from core.dashboard import DASHBOARD_WIDGETS

        return [
            {
                "id": w.id,
                "title": str(w.title),
                "icon": w.icon,
                "category": str(w.category),
                "sizes": list(w.sizes),
                "default_size": w.default_size,
                "default_zone": w.default_zone,
                "multiple": w.multiple,
                "description": str(w.description),
            }
            for w in DASHBOARD_WIDGETS
        ]

    @extend_schema(responses={200: envelope(obj(layout=array(FREE_OBJECT), widgets=array(FREE_OBJECT)))})
    def get(self, request):
        from core.dashboard import resolve_layout

        return Response({
            "status": "success",
            "data": {
                "layout": resolve_layout(request.user.dashboard_layout),
                "widgets": self._catalogue(),
            },
        })

    @extend_schema(
        request={"application/json": obj(required=("layout",), layout=array(obj(id=STRING, size=STRING, visible=BOOLEAN)))},
        responses={200: envelope(obj(layout=array(FREE_OBJECT)))},
    )
    def put(self, request):
        from core.dashboard import sanitize_layout

        layout = sanitize_layout(request.data.get("layout"))
        request.user.dashboard_layout = layout
        request.user.save(update_fields=["dashboard_layout"])
        return Response({"status": "success", "data": {"layout": layout}})


class TokenRefreshAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        request={"application/json": obj(required=("refresh_token",), refresh_token=STRING)},
        responses={200: envelope(obj(required=("access_token", "refresh_token"), access_token=STRING, refresh_token=STRING)), 401: OpenApiResponse(description="The refresh token is invalid or expired.")},
        description="Exchange a refresh token for a new pair; the one given is revoked (rotation).",
    )
    def post(self, request):
        refresh_token = request.data.get("refresh_token")
        if not refresh_token:
            return Response(
                {"status": "error", "error": {"code": "MISSING_TOKEN", "message": "refresh_token requis."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            old_refresh = RefreshToken(refresh_token)
            # Blacklist old token (rotation)
            old_refresh.blacklist()
            user_id = old_refresh["user_id"]
            user = User.objects.get(pk=user_id)
            new_refresh = RefreshToken.for_user(user)
            return Response({
                "status": "success",
                "data": {
                    "access_token": str(new_refresh.access_token),
                    "refresh_token": str(new_refresh),
                },
            })
        except Exception:
            return Response(
                {"status": "error", "error": {"code": "INVALID_TOKEN", "message": "Token invalide ou expiré."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )


# ── Resource ViewSets ───────────────────────────────────────

class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    permission_classes = [IsAuthenticated, ModulePermission]
    permission_module = "system"
    permission_feature = "users"
    filterset_class = UserFilter
    search_fields = ["email", "first_name", "last_name"]
    ordering_fields = ["email", "last_name", "created_at", "last_login"]

    def get_serializer_class(self):
        if self.action == "list":
            return UserListSerializer
        if self.action == "create":
            return UserCreateSerializer
        return UserDetailSerializer

    # Custom actions resolve to the {module}.{feature}.{action} permission via
    # this map; "invite" provisions a user so it is gated like "create".
    custom_action_map = {"invite": "create"}

    @action(detail=False, methods=["post"])
    def invite(self, request):
        """Provision a user without a password and return an activation link."""
        from django.core.exceptions import ValidationError

        from accounts.api.serializers import UserInviteSerializer
        from accounts.invitations import build_activation_url, provision_user

        serializer = UserInviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            user = provision_user(
                email=data["email"],
                last_name=data["last_name"],
                first_name=data.get("first_name", ""),
                user_type=data.get("user_type") or "human",
                job_title=data.get("job_title", ""),
                department=data.get("department", ""),
                phone=data.get("phone", ""),
                language=data.get("language") or None,
                group_names=data.get("groups") or [],
                created_by=request.user,
            )
        except ValidationError as exc:
            return Response(
                {"status": "error", "error": {"message": "; ".join(exc.messages)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "status": "success",
                "data": {
                    "id": str(user.pk),
                    "email": user.email,
                    "display_name": user.display_name,
                    "activation_url": build_activation_url(user),
                },
            },
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(responses={200: GroupSerializer(many=True)})
    @action(detail=True, methods=["get"], pagination_class=None)
    def groups(self, request, pk=None):
        user = self.get_object()
        groups = user.custom_groups.all()
        serializer = GroupSerializer(groups, many=True)
        return Response({"status": "success", "data": serializer.data})

    @extend_schema(responses={200: array(STRING)})
    @action(detail=True, methods=["get"], pagination_class=None)
    def permissions(self, request, pk=None):
        user = self.get_object()
        perms = sorted(
            Permission.objects.filter(groups__users=user).values_list("codename", flat=True).distinct()
        )
        return Response({"status": "success", "data": perms})


class GroupViewSet(viewsets.ModelViewSet):
    queryset = Group.objects.all()
    serializer_class = GroupSerializer
    permission_classes = [IsAuthenticated, ModulePermission]
    permission_module = "system"
    permission_feature = "groups"
    search_fields = ["name"]

    def destroy(self, request, *args, **kwargs):
        group = self.get_object()
        if group.users.exists():
            return Response(
                {"status": "error", "error": {"message": _("This group still has users. Remove all users before deleting.")}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)

    @extend_schema(methods=["GET"], responses={200: PermissionSerializer(many=True)})
    @extend_schema(
        methods=["POST"],
        request={"application/json": obj(required=("permissions",), permissions=array(STRING))},
        responses={200: obj(required=("status",), status=SUCCESS)},
    )
    @action(detail=True, methods=["get", "post"], pagination_class=None)
    def permissions(self, request, pk=None):
        group = self.get_object()
        if request.method == "GET":
            perms = group.permissions.all()
            serializer = PermissionSerializer(perms, many=True)
            return Response({"status": "success", "data": serializer.data})
        # POST: add permissions by codename list
        codenames = request.data.get("permissions", [])
        perms = Permission.objects.filter(codename__in=codenames)
        group.permissions.add(*perms)
        return Response({"status": "success"})

    @extend_schema(methods=["GET"], responses={200: UserListSerializer(many=True)})
    @extend_schema(
        methods=["POST"],
        request={"application/json": obj(required=("users",), users=array(UUID))},
        responses={200: obj(required=("status",), status=SUCCESS)},
    )
    @action(detail=True, methods=["get", "post"], pagination_class=None)
    def users(self, request, pk=None):
        group = self.get_object()
        if request.method == "GET":
            users = group.users.all()
            serializer = UserListSerializer(users, many=True)
            return Response({"status": "success", "data": serializer.data})
        # POST: add users by ID list
        user_ids = request.data.get("users", [])
        users = User.objects.filter(pk__in=user_ids)
        group.users.add(*users)
        return Response({"status": "success"})


class PermissionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    permission_classes = [IsAuthenticated, ModulePermission]
    permission_module = "system"
    permission_feature = "groups"
    filterset_class = PermissionFilter
    search_fields = ["codename", "name"]

    @extend_schema(responses={200: envelope({
        "type": "object",
        "additionalProperties": obj(
            required=("label", "features"),
            label=STRING,
            features={"type": "object", "additionalProperties": obj(
                required=("label", "permissions"), label=STRING, permissions=array(ref("Permission")),
            )},
        ),
    })})
    @action(detail=False, methods=["get"], pagination_class=None)
    def by_module(self, request):
        """Permissions grouped by module then feature."""
        from accounts.constants import MODULE_LABELS, PERMISSION_REGISTRY

        result = {}
        for perm in Permission.objects.all():
            mod = perm.module
            if mod not in result:
                result[mod] = {"label": MODULE_LABELS.get(mod, mod), "features": {}}
            feat = perm.feature
            if feat not in result[mod]["features"]:
                feat_info = PERMISSION_REGISTRY.get(mod, {}).get(feat, {})
                result[mod]["features"][feat] = {
                    "label": feat_info.get("label", feat),
                    "permissions": [],
                }
            result[mod]["features"][feat]["permissions"].append(
                PermissionSerializer(perm).data
            )
        return Response({"status": "success", "data": result})


class AccessLogViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = AccessLog.objects.select_related("user")
    serializer_class = AccessLogSerializer
    permission_classes = [IsAuthenticated, ModulePermission]
    permission_module = "system"
    permission_feature = "audit_trail"
    filterset_class = AccessLogFilter
    ordering_fields = ["timestamp"]


# ── Company Settings ────────────────────────────────────────

class CompanySettingsAPIView(APIView):
    permission_classes = [IsAuthenticated, ModulePermission]
    permission_module = "system"
    permission_feature = "config"

    @extend_schema(responses=CompanySettingsSerializer)
    def get(self, request):
        instance = CompanySettings.get()
        serializer = CompanySettingsSerializer(instance)
        return Response({"status": "success", "data": serializer.data})

    @extend_schema(request=CompanySettingsSerializer, responses=CompanySettingsSerializer)
    def patch(self, request):
        instance = CompanySettings.get()
        serializer = CompanySettingsSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"status": "success", "data": serializer.data})


class SingleSignOnAPIView(APIView):
    """How this instance signs people in through an identity provider.

    The addresses to register at the identity provider (redirect address of
    OpenID Connect, entity ID, assertion consumer service and metadata of
    SAML) and whether a first sign-in creates or links an account. Read only :
    single sign-on is configured by the settings of the instance. Never the
    client secret.
    """

    permission_classes = [IsAuthenticated, ModulePermission]
    permission_module = "system"
    permission_feature = "config"

    @extend_schema(responses={200: envelope(obj(
        oidc=obj(enabled=BOOLEAN, name=STRING, issuer=STRING, client_id=STRING, scopes=array(STRING),
                 groups_claim=STRING, redirect_uri=STRING),
        saml=obj(enabled=BOOLEAN, name=STRING, identity_provider_entity_id=STRING,
                 identity_provider_sso_url=STRING, service_provider_entity_id=STRING,
                 assertion_consumer_service_url=STRING, metadata_url=STRING, email_attribute=STRING,
                 groups_attribute=STRING),
        create_users=BOOLEAN, link_existing_users=BOOLEAN,
    ))})
    def get(self, request):
        from accounts.sso import describe

        return Response({"status": "success", "data": describe(request)})


class DependenciesAPIView(APIView):
    """The third-party components Cairn is built on, with their official repository.

    Same registry as the About modal (``core.dependencies``) : an integrator can
    read the component inventory of a running instance without scraping the UI.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: envelope(array(obj(
        name=STRING, owner=STRING, version=STRING, url=STRING, purpose=STRING, group=STRING,
    )), count=INTEGER)})
    def get(self, request):
        from core.dependencies import serialize_dependencies

        data = serialize_dependencies()
        return Response({"status": "success", "count": len(data), "data": data})


class AccessibilityAPIView(APIView):
    """What Cairn states about its own accessibility.

    Same statement as the About dialog (``core.accessibility``), in the language
    of the request : the standard, its version and its level, the conformance
    status (``not_assessed`` until a person has evaluated the product against
    every criterion), the automated checks it rests on and where to report a
    barrier.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: envelope(FREE_OBJECT)})
    def get(self, request):
        from core.accessibility import statement

        return Response({"status": "success", "data": statement()})


class GlossaryAPIView(APIView):
    """The vocabulary of the application : its terms and its acronyms.

    Same registry as the glossary page (``core.glossary``), in the language of
    the request. ``?q=`` keeps what answers a word, by any of the names a
    thing is known by : an integration can speak the words the interface
    shows, and map the ones its users know (*actif*, *audit*) to them.
    """

    permission_classes = [IsAuthenticated]
    MAX_QUERY_LENGTH = 128

    @extend_schema(
        parameters=[OpenApiParameter("q", str, description="Keep the terms and acronyms that answer this word.")],
        responses={200: envelope(obj(terms=array(FREE_OBJECT), acronyms=array(FREE_OBJECT)), count=INTEGER)},
    )
    def get(self, request):
        from core import glossary

        query = str(request.query_params.get("q", "")).strip()[: self.MAX_QUERY_LENGTH]
        data = glossary.as_payload(query)
        return Response({
            "status": "success",
            "count": len(data["terms"]) + len(data["acronyms"]),
            "data": data,
        })


class UpdateCheckAPIView(APIView):
    """Whether a newer Cairn release is published, and which one.

    Same answer as the About modal (``core.updates``) : ``state`` is one of
    ``outdated``, ``current``, ``unknown`` (unreachable, or a build with no
    release number) or ``disabled`` (the check is switched off on this
    instance). Lets a fleet operator poll their estate for stale deployments.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: envelope(FREE_OBJECT)})
    def get(self, request):
        from core.updates import update_status

        return Response({"status": "success", "data": update_status()})


# ── Helpers ─────────────────────────────────────────────────

def _get_client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class NotificationViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    """The authenticated user's own notifications (own-data, no module permission)."""

    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        from accounts.api.serializers import NotificationSerializer

        return NotificationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # the OpenAPI schema (core/openapi.py)
            return Notification.objects.none()
        qs = self.request.user.notifications.all()
        if self.request.query_params.get("unread") in ("1", "true", "True"):
            qs = qs.filter(is_read=False)
        return qs

    @extend_schema(responses={200: obj(required=("unread",), unread=INTEGER)})
    @action(detail=False, methods=["get"])
    def unread_count(self, request):
        return Response({"unread": request.user.notifications.filter(is_read=False).count()})

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.mark_read()
        return Response({"id": str(notification.pk), "is_read": True})

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        updated = request.user.notifications.filter(is_read=False).update(
            is_read=True, read_at=timezone.now()
        )
        return Response({"marked_read": updated})


class SavedFilterViewSet(viewsets.ModelViewSet):
    """Per-user named list filters; reads include filters shared with everyone,
    but only the owner may modify or delete one. Filter by ?view_key=."""

    serializer_class = SavedFilterSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # the OpenAPI schema (core/openapi.py)
            return SavedFilter.objects.none()
        from django.db.models import Q

        user = self.request.user
        qs = SavedFilter.objects.filter(Q(owner=user) | Q(is_shared=True)).select_related("owner")
        view_key = self.request.query_params.get("view_key")
        if view_key:
            qs = qs.filter(view_key=view_key)
        return qs

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def _assert_owner(self, instance):
        from rest_framework.exceptions import PermissionDenied

        if instance.owner_id != self.request.user.id:
            raise PermissionDenied("Only the owner can modify this saved filter.")

    def perform_update(self, serializer):
        self._assert_owner(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._assert_owner(instance)
        instance.delete()
