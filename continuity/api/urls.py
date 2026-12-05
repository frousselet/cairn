# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""REST routes of module 10 under /api/v1/continuity/ (README §5).

Registered flat : an entry is filtered by its analysis (``?analysis_id=``), a
step and an exercise by their plan (``?plan_id=``), so every record keeps one
stable URL.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"analyses", views.BusinessImpactAnalysisViewSet)
router.register(r"bia-entries", views.BiaEntryViewSet)
router.register(r"plans", views.ContinuityPlanViewSet)
router.register(r"recovery-steps", views.RecoveryStepViewSet)
router.register(r"exercises", views.ContinuityExerciseViewSet)
router.register(r"activations", views.PlanActivationViewSet)

app_name = "continuity-api"

urlpatterns = [
    path("", include(router.urls)),
]
