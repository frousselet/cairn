# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The OpenAPI schema of the REST API and its viewer, for a signed-in person (:mod:`core.openapi`)."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView
from drf_spectacular.views import SpectacularAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.openapi import generated_schema


class SchemaView(SpectacularAPIView):
    """``GET /api/v1/schema/`` : the OpenAPI 3 document, YAML or ``?format=json``."""

    permission_classes = [IsAuthenticated]

    def _get_schema_response(self, request):
        return Response(
            data=generated_schema(),
            headers={"Content-Disposition": f'inline; filename="{self._get_filename(request, "")}"'},
        )

    def _get_filename(self, request, version):
        renderer = self.perform_content_negotiation(request, force=True)[0]
        return "cairn-openapi.{}".format("json" if "json" in renderer.format else "yaml")


class ApiDocsView(LoginRequiredMixin, TemplateView):
    """``GET /api/v1/docs/`` : the schema in Swagger UI, served from the instance."""

    template_name = "core/api_docs.html"
