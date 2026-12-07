# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Web pages of the webhooks, mounted at ``/webhooks/``."""

from django.urls import path

from webhooks import views

app_name = "webhooks"

urlpatterns = [
    path("", views.WebhookListView.as_view(), name="webhook-list"),
    path("table-body/", views.WebhookTableBodyView.as_view(), name="webhook-table-body"),
    path("create/", views.WebhookCreateView.as_view(), name="webhook-create"),
    path("<uuid:pk>/", views.WebhookDetailView.as_view(), name="webhook-detail"),
    path("<uuid:pk>/edit/", views.WebhookUpdateView.as_view(), name="webhook-update"),
    path("<uuid:pk>/delete/", views.WebhookDeleteView.as_view(), name="webhook-delete"),
    path("<uuid:pk>/rotate-secret/", views.WebhookRotateSecretView.as_view(), name="webhook-rotate-secret"),
    path("<uuid:pk>/test/", views.WebhookTestView.as_view(), name="webhook-test"),
]
