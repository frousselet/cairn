# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from rest_framework import serializers

from webhooks.constants import WebhookAction
from webhooks.delivery import TargetRefused, check_address
from webhooks.events import module_choices
from webhooks.models import Webhook, WebhookDelivery


class WebhookSerializer(serializers.ModelSerializer):
    """A webhook. The secret is never read back : it is answered once, on creation and on rotation."""

    modules = serializers.ListField(
        child=serializers.ChoiceField(choices=module_choices()), required=False,
        help_text="Modules whose events are sent; empty for every module, including those added later.",
    )
    actions = serializers.ListField(
        child=serializers.ChoiceField(choices=WebhookAction.choices), min_length=1,
        help_text="Events sent : created, updated, deleted, transitioned.",
    )
    owner = serializers.UUIDField(source="owner_id", read_only=True)
    owner_name = serializers.CharField(source="owner.display_name", read_only=True)
    secret_hint = serializers.CharField(read_only=True, help_text="The last four characters of the secret.")

    class Meta:
        model = Webhook
        fields = [
            "id", "name", "url", "modules", "actions", "is_active",
            "owner", "owner_name", "secret_hint", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_url(self, value):
        try:
            check_address(value)
        except TargetRefused as exc:
            # The sentence written for the person, never the exception itself.
            raise serializers.ValidationError(exc.detail) from exc
        return value

    def validate_modules(self, value):
        return sorted(set(value))

    def validate_actions(self, value):
        return [action for action in WebhookAction.values if action in value]


class WebhookCreatedSerializer(WebhookSerializer):
    """A webhook just created, with its secret : the only time it is read."""

    secret = serializers.CharField(read_only=True, help_text="The secret, shown this once : keep it.")

    class Meta(WebhookSerializer.Meta):
        fields = [*WebhookSerializer.Meta.fields, "secret"]


class WebhookSecretSerializer(serializers.Serializer):
    secret = serializers.CharField(read_only=True, help_text="The new secret, shown this once : keep it.")


class WebhookDeliverySerializer(serializers.ModelSerializer):
    """One delivery of an event : the payload as it was signed, and how its attempts went."""

    class Meta:
        model = WebhookDelivery
        fields = [
            "id", "event", "payload", "state", "attempts", "last_status_code", "last_error",
            "next_attempt_at", "created_at", "delivered_at",
        ]
        read_only_fields = fields
