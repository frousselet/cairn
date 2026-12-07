# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""``/api/v1/webhooks/`` : the webhooks of the caller, their secret, their deliveries.

A webhook acts as its owner : the caller reaches their own webhooks, a
superuser every one. A webhook is created for the caller, never for someone
else : an identity is not handed over by a request.
"""

from django.utils.translation import gettext as _
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.api.permissions import ModulePermission
from core.openapi import STRING, array
from webhooks import delivery
from webhooks.api.serializers import (
    WebhookCreatedSerializer,
    WebhookDeliverySerializer,
    WebhookSecretSerializer,
    WebhookSerializer,
)
from webhooks.constants import DeliveryState
from webhooks.events import event_types
from webhooks.models import Webhook
from webhooks.views import webhooks_of


class WebhookViewSet(viewsets.ModelViewSet):
    serializer_class = WebhookSerializer
    permission_classes = [IsAuthenticated, ModulePermission]
    permission_module = "system"
    permission_feature = "webhooks"
    custom_action_map = {"rotate_secret": "update", "test": "update", "deliveries": "read", "events": "read"}
    search_fields = ["name", "url"]
    ordering_fields = ["name", "created_at"]
    filterset_fields = ["is_active"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            # The schema is drawn without a caller : the model is all it needs.
            return Webhook.objects.none()
        return webhooks_of(self.request.user)

    @extend_schema(responses={201: WebhookCreatedSerializer})
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        webhook = serializer.save(owner=request.user)
        data = WebhookCreatedSerializer(webhook, context=self.get_serializer_context()).data
        data["secret"] = webhook.secret
        return Response(data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses={200: WebhookSecretSerializer},
                   description="Give the webhook a new secret and answer it, this once. The previous one no longer signs anything.")
    @action(detail=True, methods=["post"], url_path="rotate-secret")
    def rotate_secret(self, request, pk=None):
        webhook = self.get_object()
        return Response({"secret": webhook.rotate_secret()})

    @extend_schema(
        request=None,
        responses={200: WebhookDeliverySerializer,
                   409: OpenApiResponse(description="Webhooks are turned off on this instance (WEBHOOKS_ENABLED).")},
        description="Send the ping event to the webhook now, once, and answer how the attempt went.",
    )
    @action(detail=True, methods=["post"])
    def test(self, request, pk=None):
        webhook = self.get_object()
        try:
            row = delivery.send_test_event(webhook, request.user)
        except delivery.WebhooksDisabled:
            return Response(
                {"detail": _("Webhooks are turned off on this instance : nothing is sent.")},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(WebhookDeliverySerializer(row).data)

    @extend_schema(responses={200: WebhookDeliverySerializer(many=True)},
                   description="The deliveries of the webhook, newest first.")
    @action(detail=True, methods=["get"])
    def deliveries(self, request, pk=None):
        webhook = self.get_object()
        rows = webhook.deliveries.exclude(state=DeliveryState.QUEUED).order_by("-created_at")
        page = self.paginate_queryset(rows)
        if page is not None:
            return self.get_paginated_response(WebhookDeliverySerializer(page, many=True).data)
        return Response(WebhookDeliverySerializer(rows, many=True).data)

    @extend_schema(responses={200: array(STRING)},
                   description="Every event a webhook may receive : <module>.<entity>.<action>.")
    @action(detail=False, methods=["get"], pagination_class=None)
    def events(self, request):
        return Response(event_types())
