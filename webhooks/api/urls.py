# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from webhooks.api.views import WebhookViewSet

router = SimpleRouter()
router.register("", WebhookViewSet, basename="webhook")

urlpatterns = [
    path("", include(router.urls)),
]
