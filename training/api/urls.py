# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""URL routes for the training REST API, mounted at ``/api/v1/training/``
(README §5). Enrolments publish no create, update or delete route (RG-TRN-07)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"courses", views.TrainingCourseViewSet)
router.register(r"competencies", views.CompetencyViewSet)
router.register(r"campaigns", views.TrainingCampaignViewSet)
router.register(r"enrolments", views.TrainingEnrolmentViewSet)

app_name = "training-api"

urlpatterns = [
    path("matrix/", views.MatrixView.as_view(), name="matrix"),
    path("", include(router.urls)),
]
