# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The webhooks register (``/webhooks/``) : a person's subscriptions and their deliveries.

A webhook acts as its owner : the register lists the webhooks of the person
signed in, and every webhook to a superuser. Nobody else opens, edits or
deletes one, whatever their permissions : what a webhook sends is what its
owner may read. No view mixes in ``ScopeFilterMixin`` : a webhook is filed
under no scope, its deliveries are filtered by the scopes of its owner when
they are sent.
"""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from accounts.views import PermissionRequiredMixin
from core.mixins import (
    AdvancedFilterMixin,
    ColumnPreferenceMixin,
    CompleteOnRecordMixin,
    ConfirmDeleteShellMixin,
    HtmxFormMixin,
    ListSummaryMixin,
    PredefinedFilterMixin,
    SavedFilterMixin,
    SortableListMixin,
    TableBodyPaginatedMixin,
)
from webhooks import delivery
from webhooks.constants import DeliveryState
from webhooks.forms import WebhookForm
from webhooks.models import Webhook, WebhookDelivery

PAGE_SIZE = 50
#: The deliveries a webhook page lists, newest first.
DELIVERIES_SHOWN = 50
#: Where the secret waits, in the session, for the page that shows it once.
SECRET_SESSION_KEY = "webhooks.secret.{pk}"

WEBHOOK_FILTER_GROUPS = [
    {"param": "active", "field": "is_active", "label": _l("Active"),
     "options": [("True", _l("Yes")), ("False", _l("No"))]},
]
WEBHOOK_COLUMNS = [
    {"key": "name", "label": _l("Name"), "always": True},
    {"key": "url", "label": _l("Address")},
    {"key": "owner", "label": _l("Owner")},
    {"key": "active", "label": _l("Active")},
    {"key": "actions", "label": _l("Actions"), "always": True},
]
WEBHOOK_SORTABLE_FIELDS = {"name": "name", "url": "url", "owner": "owner__last_name", "active": "is_active"}
WEBHOOK_SEARCH_FIELDS = ["name", "url"]


def webhooks_of(user):
    """The webhooks ``user`` may open : their own, every one for a superuser."""
    queryset = Webhook.objects.select_related("owner")
    return queryset if user.is_superuser else queryset.filter(owner=user)


def _keep_secret_for_the_page(request, webhook, secret):
    request.session[SECRET_SESSION_KEY.format(pk=webhook.pk)] = secret


class _OwnWebhooksMixin:
    """The views of one webhook reach those of the person signed in only."""

    def get_queryset(self):
        return webhooks_of(self.request.user)


class _WebhookFormMixin:
    model = Webhook
    form_class = WebhookForm
    template_name = "webhooks/webhook_form.html"
    modal_template_name = "webhooks/webhook_form_modal.html"
    land_on_record = True
    modal_title_create = _l("New webhook")
    modal_title_update = _l("Edit webhook")

    def get_success_url(self):
        return reverse("webhooks:webhook-detail", args=[self.object.pk])

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if not ctx.get("is_modal"):
            obj = getattr(self, "object", None)
            ctx["cancel_url"] = (
                self.get_success_url() if obj is not None and obj.pk else reverse("webhooks:webhook-list")
            )
            ctx["form_nav"] = "webhooks:webhook-list"
        return ctx


class _WebhookListBase:
    """What the register and its rows share. First in the bases : its
    ``permission_required`` must not be hidden by the mixin's ``None``."""

    model = Webhook
    permission_required = "system.webhooks.read"
    filter_groups = WEBHOOK_FILTER_GROUPS
    context_object_name = "webhooks"
    paginate_by = PAGE_SIZE
    sortable_fields = WEBHOOK_SORTABLE_FIELDS
    default_sort = "name"
    search_fields = WEBHOOK_SEARCH_FIELDS

    def get_queryset(self):
        qs = self._apply_sorting(webhooks_of(self.request.user))
        qs = self.filter_queryset_predefined(qs)
        return self.filter_queryset_advanced(qs)


class WebhookListView(
    _WebhookListBase, LoginRequiredMixin, PermissionRequiredMixin, ListSummaryMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SavedFilterMixin, ColumnPreferenceMixin, SortableListMixin, ListView,
):
    template_name = "webhooks/webhook_list.html"
    columns = WEBHOOK_COLUMNS

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["webhooks_enabled"] = settings.WEBHOOKS_ENABLED
        base = getattr(self, "_summary_base_qs", None)
        if base is not None:
            ctx["list_kpis"] = [
                {"label": _("Active"), "value": base.filter(is_active=True).count(), "icon": "broadcast",
                 "tone": "accent"},
                {"label": _("Failed deliveries"), "icon": "exclamation-octagon", "tone": "danger",
                 "value": WebhookDelivery.objects.filter(webhook__in=base, state=DeliveryState.FAILED).count()},
            ]
        return ctx


class WebhookTableBodyView(
    _WebhookListBase, LoginRequiredMixin, PermissionRequiredMixin, TableBodyPaginatedMixin, PredefinedFilterMixin,
    AdvancedFilterMixin, SortableListMixin, ListView,
):
    template_name = "webhooks/webhook_table_body.html"


class WebhookDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, _OwnWebhooksMixin, CompleteOnRecordMixin, DetailView,
):
    model = Webhook
    permission_required = "system.webhooks.read"
    template_name = "webhooks/webhook_detail.html"
    context_object_name = "webhook"
    edit_url_name = "webhooks:webhook-update"
    edit_permission = "system.webhooks.update"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        webhook = self.object
        ctx["webhooks_enabled"] = settings.WEBHOOKS_ENABLED
        # Shown once : the page that follows a creation or a rotation.
        ctx["new_secret"] = self.request.session.pop(SECRET_SESSION_KEY.format(pk=webhook.pk), None)
        shown = webhook.deliveries.exclude(state=DeliveryState.QUEUED)
        ctx["deliveries"] = shown[:DELIVERIES_SHOWN]
        ctx["delivery_count"] = shown.count()
        ctx["failed_count"] = shown.filter(state=DeliveryState.FAILED).count()
        ctx["last_delivery"] = shown.filter(state=DeliveryState.DELIVERED).order_by("-delivered_at").first()
        ctx["event_count"] = len(webhook.actions)
        return ctx


class WebhookCreateView(LoginRequiredMixin, PermissionRequiredMixin, _WebhookFormMixin, HtmxFormMixin, CreateView):
    permission_required = "system.webhooks.create"

    def form_valid(self, form):
        # A webhook acts as the person who creates it : the owner is never chosen.
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        _keep_secret_for_the_page(self.request, self.object, self.object.secret)
        return response


class WebhookUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, _OwnWebhooksMixin, _WebhookFormMixin, HtmxFormMixin, UpdateView,
):
    permission_required = "system.webhooks.update"


class WebhookDeleteView(
    LoginRequiredMixin, ConfirmDeleteShellMixin, PermissionRequiredMixin, _OwnWebhooksMixin, DeleteView,
):
    model = Webhook
    permission_required = "system.webhooks.delete"
    template_name = "webhooks/webhook_confirm_delete_modal.html"

    def get_success_url(self):
        return reverse("webhooks:webhook-list")

    def form_valid(self, form):
        self.object = self.get_object()
        self.object.delete()
        messages.success(self.request, _('The webhook "%(name)s" is deleted.') % {"name": self.object.name})
        if self.request.headers.get("HX-Request") == "true":
            return HttpResponse(status=204, headers={"HX-Redirect": self.get_success_url()})
        return redirect(self.get_success_url())


class _WebhookActionView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """A button of the page of a webhook : a POST, then back to the page."""

    permission_required = "system.webhooks.update"

    def webhook(self, pk):
        from core.scoping import get_scoped_object_or_404

        return get_scoped_object_or_404(self.request.user, webhooks_of(self.request.user), pk=pk)


class WebhookRotateSecretView(_WebhookActionView):
    def post(self, request, pk):
        webhook = self.webhook(pk)
        _keep_secret_for_the_page(request, webhook, webhook.rotate_secret())
        messages.success(request, _("The webhook has a new secret : the previous one no longer signs anything."))
        return redirect(webhook.get_absolute_url())


class WebhookTestView(_WebhookActionView):
    def post(self, request, pk):
        webhook = self.webhook(pk)
        try:
            row = delivery.send_test_event(webhook, request.user)
        except delivery.WebhooksDisabled:
            messages.error(request, _("Webhooks are turned off on this instance : nothing is sent."))
            return redirect(webhook.get_absolute_url())
        if row.state == DeliveryState.DELIVERED:
            messages.success(
                request, _("Test event delivered : the receiver answered %(code)s.") % {"code": row.last_status_code},
            )
        else:
            messages.error(request, _("Test event not delivered : %(error)s") % {"error": row.last_error})
        return redirect(webhook.get_absolute_url())
