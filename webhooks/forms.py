# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The form of a webhook : where its events go, and which events."""

from django import forms
from django.utils.translation import gettext_lazy as _

from core.modal_forms import SteppedFormMixin, Step
from webhooks.constants import WebhookAction
from webhooks.delivery import TargetRefused, check_address
from webhooks.events import module_choices
from webhooks.models import Webhook

FORM_WIDGET_ATTRS = {"class": "form-control"}
SELECT_ATTRS = {"class": "form-select"}


class WebhookForm(SteppedFormMixin, forms.ModelForm):
    """A webhook : the receiver, then the events it receives.

    The secret is never a field : Cairn generates it and shows it once.
    """

    modules = forms.MultipleChoiceField(
        label=_("Modules"),
        choices=module_choices,
        required=False,
        widget=forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 6}),
        help_text=_("None selected : every module, including those added later."),
    )
    actions = forms.MultipleChoiceField(
        label=_("Events"),
        choices=WebhookAction.choices,
        widget=forms.SelectMultiple(attrs={**SELECT_ATTRS, "size": 4}),
    )

    steps = [
        Step(_("Receiver"), "broadcast", ["name", "url", "is_active"], key="receiver"),
        Step(_("Events"), "bell", ["modules", "actions"], key="events"),
    ]

    class Meta:
        model = Webhook
        fields = ["name", "url", "modules", "actions", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={**FORM_WIDGET_ATTRS, "autocomplete": "off"}),
            "url": forms.URLInput(attrs={**FORM_WIDGET_ATTRS, "autocomplete": "off", "spellcheck": "false"}),
        }
        help_texts = {
            "name": _("For example : security monitoring tool, ticketing tool."),
            "url": _("Cairn sends each event there in a POST request, signed with the secret of the webhook."),
            "is_active": _("Turned off, the webhook receives nothing and its pending deliveries are cancelled."),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance._state.adding and "actions" in self.fields and not self.is_bound:
            self.initial.setdefault("actions", list(WebhookAction.values))

    def clean_url(self):
        url = self.cleaned_data.get("url") or ""
        try:
            check_address(url)
        except TargetRefused as exc:
            raise forms.ValidationError(exc.detail) from exc
        return url
