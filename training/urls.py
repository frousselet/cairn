# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Web URL patterns for module 9 (training), mounted at ``/training/``.

No transition routes : every state change posts to the generic
``workflow:transition`` endpoint from the lifecycle stepper.
"""

from django.urls import path

from . import views

app_name = "training"

urlpatterns = [
    # Courses
    path("courses/", views.CourseListView.as_view(), name="course-list"),
    path("courses/table-body/", views.CourseTableBodyView.as_view(), name="course-table-body"),
    path("courses/create/", views.CourseCreateView.as_view(), name="course-create"),
    path("courses/<uuid:pk>/", views.CourseDetailView.as_view(), name="course-detail"),
    path("courses/<uuid:pk>/edit/", views.CourseUpdateView.as_view(), name="course-update"),
    path("courses/<uuid:pk>/delete/", views.CourseDeleteView.as_view(), name="course-delete"),
    # Competencies
    path("competencies/", views.CompetencyListView.as_view(), name="competency-list"),
    path("competencies/table-body/", views.CompetencyTableBodyView.as_view(), name="competency-table-body"),
    path("competencies/create/", views.CompetencyCreateView.as_view(), name="competency-create"),
    path("competencies/<uuid:pk>/", views.CompetencyDetailView.as_view(), name="competency-detail"),
    path("competencies/<uuid:pk>/edit/", views.CompetencyUpdateView.as_view(), name="competency-update"),
    path("competencies/<uuid:pk>/delete/", views.CompetencyDeleteView.as_view(), name="competency-delete"),
    # Campaigns
    path("campaigns/", views.CampaignListView.as_view(), name="campaign-list"),
    path("campaigns/table-body/", views.CampaignTableBodyView.as_view(), name="campaign-table-body"),
    path("campaigns/create/", views.CampaignCreateView.as_view(), name="campaign-create"),
    path("campaigns/<uuid:pk>/", views.CampaignDetailView.as_view(), name="campaign-detail"),
    path("campaigns/<uuid:pk>/edit/", views.CampaignUpdateView.as_view(), name="campaign-update"),
    path("campaigns/<uuid:pk>/delete/", views.CampaignDeleteView.as_view(), name="campaign-delete"),
    path("campaigns/<uuid:pk>/add-newcomers/", views.CampaignAddNewcomersView.as_view(), name="campaign-add-newcomers"),
    path("campaigns/<uuid:pk>/record/", views.CampaignRecordView.as_view(), name="campaign-record"),
    path("campaigns/<uuid:pk>/import/", views.CampaignImportView.as_view(), name="campaign-import"),
    path("enrolments/<uuid:pk>/excuse/", views.EnrolmentExcuseView.as_view(), name="enrolment-excuse"),
    # The competency matrix
    path("matrix/", views.MatrixView.as_view(), name="matrix"),
    path("matrix/export/", views.MatrixExportView.as_view(), name="matrix-export"),
    # Personal : the current user's trainings
    path("mine/", views.MyTrainingsView.as_view(), name="my-trainings"),
    path("mine/<uuid:pk>/self-attest/", views.SelfAttestView.as_view(), name="self-attest"),
]
