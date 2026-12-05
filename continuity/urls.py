# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""URL contract of module 10 (business continuity). Route names are fixed :
notifications, search, the calendar, the kanban and the reverse cards rely on
them."""

from django.urls import path

from continuity import views

app_name = "continuity"

urlpatterns = [
    # Business impact analyses
    path("analyses/", views.AnalysisListView.as_view(), name="analysis-list"),
    path("analyses/create/", views.AnalysisCreateView.as_view(), name="analysis-create"),
    path("analyses/<uuid:pk>/", views.AnalysisDetailView.as_view(), name="analysis-detail"),
    path("analyses/<uuid:pk>/edit/", views.AnalysisUpdateView.as_view(), name="analysis-update"),
    path("analyses/<uuid:pk>/delete/", views.AnalysisDeleteView.as_view(), name="analysis-delete"),
    path("analyses/<uuid:analysis_pk>/entries/create/", views.BiaEntryCreateView.as_view(), name="entry-create"),
    path("entries/<uuid:pk>/edit/", views.BiaEntryUpdateView.as_view(), name="entry-update"),
    path("entries/<uuid:pk>/impacts/", views.BiaEntryImpactView.as_view(), name="entry-impacts"),
    path("entries/<uuid:pk>/delete/", views.BiaEntryDeleteView.as_view(), name="entry-delete"),
    # Continuity plans
    path("plans/", views.PlanListView.as_view(), name="plan-list"),
    path("plans/create/", views.PlanCreateView.as_view(), name="plan-create"),
    path("plans/<uuid:pk>/", views.PlanDetailView.as_view(), name="plan-detail"),
    path("plans/<uuid:pk>/edit/", views.PlanUpdateView.as_view(), name="plan-update"),
    path("plans/<uuid:pk>/delete/", views.PlanDeleteView.as_view(), name="plan-delete"),
    path("plans/<uuid:plan_pk>/steps/create/", views.RecoveryStepCreateView.as_view(), name="step-create"),
    path("steps/<uuid:pk>/edit/", views.RecoveryStepUpdateView.as_view(), name="step-update"),
    path("steps/<uuid:pk>/delete/", views.RecoveryStepDeleteView.as_view(), name="step-delete"),
    path("steps/<uuid:pk>/move/<str:direction>/", views.RecoveryStepMoveView.as_view(), name="step-move"),
    # Exercises
    path("exercises/", views.ExerciseListView.as_view(), name="exercise-list"),
    path("exercises/create/", views.ExerciseCreateView.as_view(), name="exercise-create"),
    path("exercises/<uuid:pk>/", views.ExerciseDetailView.as_view(), name="exercise-detail"),
    path("exercises/<uuid:pk>/edit/", views.ExerciseUpdateView.as_view(), name="exercise-update"),
    path("exercises/<uuid:pk>/delete/", views.ExerciseDeleteView.as_view(), name="exercise-delete"),
    path("exercises/<uuid:pk>/raise-finding/", views.RaiseFindingView.as_view(), name="exercise-raise-finding"),
    # Activations
    path("activations/", views.ActivationListView.as_view(), name="activation-list"),
    path("activations/create/", views.ActivatePlanView.as_view(), name="activation-create"),
    path("activations/<uuid:pk>/", views.ActivationDetailView.as_view(), name="activation-detail"),
    path("activations/<uuid:pk>/log/", views.LogEntryCreateView.as_view(), name="activation-log"),
]
