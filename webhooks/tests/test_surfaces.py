# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The webhooks through the pages, the REST API and the MCP server."""

import json

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Permission
from accounts.tests.factories import GroupFactory, UserFactory
from mcp.server import McpServer
from mcp.tools import register_all_tools
from webhooks import delivery
from webhooks.constants import DeliveryState, WebhookAction
from webhooks.models import Webhook
from webhooks.tests.factories import WebhookDeliveryFactory, WebhookFactory

pytestmark = pytest.mark.django_db


def _holder(*codenames):
    """A user given the webhook permissions named, and no scope restriction."""
    user = UserFactory(is_superuser=False)
    group = GroupFactory()
    group.permissions.set(Permission.objects.filter(codename__in=codenames))
    group.users.add(user)
    return user


ALL = ("system.webhooks.read", "system.webhooks.create", "system.webhooks.update", "system.webhooks.delete")


@pytest.fixture
def owner():
    return _holder(*ALL)


@pytest.fixture
def signed_in(client, owner):
    client.force_login(owner)
    return client


@pytest.fixture
def delivered(monkeypatch):
    """Every attempt is answered 200 by the receiver."""
    monkeypatch.setattr(delivery, "post", lambda url, body, headers, transport=None: 200)


class TestThePages:
    def test_the_register_lists_the_own_webhooks_only(self, signed_in, owner):
        mine = WebhookFactory(owner=owner, name="Mine")
        WebhookFactory(name="Someone else's")

        response = signed_in.get(reverse("webhooks:webhook-list"))

        assert response.status_code == 200
        assert list(response.context["webhooks"]) == [mine]
        assert "Webhooks are turned off on this instance" in response.content.decode()

    def test_a_superuser_lists_every_webhook(self, client):
        client.force_login(UserFactory(is_superuser=True))
        WebhookFactory(), WebhookFactory()

        response = client.get(reverse("webhooks:webhook-list"))

        assert len(response.context["webhooks"]) == 2

    def test_the_webhook_of_someone_else_is_unknown(self, signed_in):
        theirs = WebhookFactory()

        for name in ("webhook-detail", "webhook-update", "webhook-delete"):
            assert signed_in.get(reverse(f"webhooks:{name}", args=[theirs.pk])).status_code == 404
        assert signed_in.post(reverse("webhooks:webhook-rotate-secret", args=[theirs.pk])).status_code == 404

    def test_a_creation_files_the_webhook_under_its_author_and_shows_the_secret_once(self, signed_in, owner):
        response = signed_in.post(reverse("webhooks:webhook-create"), {
            "name": "SIEM", "url": "https://siem.example.com/in", "actions": ["created", "deleted"],
            "is_active": "on",
        })

        webhook = Webhook.objects.get()
        assert response.status_code == 302 and response.url == webhook.get_absolute_url()
        assert webhook.owner == owner
        assert webhook.actions == ["created", "deleted"]
        first = signed_in.get(webhook.get_absolute_url()).content.decode()
        assert webhook.secret in first
        assert webhook.secret not in signed_in.get(webhook.get_absolute_url()).content.decode()

    def test_an_address_cairn_does_not_send_to_is_refused(self, signed_in):
        response = signed_in.post(reverse("webhooks:webhook-create"), {
            "name": "Internal", "url": "http://10.0.0.8/in", "actions": ["created"],
        })

        assert response.status_code == 200
        assert "url" in response.context["form"].errors
        assert not Webhook.objects.exists()

    def test_a_rotation_shows_the_new_secret(self, signed_in, owner):
        webhook = WebhookFactory(owner=owner)
        before = webhook.secret

        response = signed_in.post(reverse("webhooks:webhook-rotate-secret", args=[webhook.pk]), follow=True)

        webhook.refresh_from_db()
        assert webhook.secret != before
        assert webhook.secret in response.content.decode()

    def test_the_test_event_says_webhooks_are_off(self, signed_in, owner):
        webhook = WebhookFactory(owner=owner)

        response = signed_in.post(reverse("webhooks:webhook-test", args=[webhook.pk]), follow=True)

        assert "Webhooks are turned off on this instance" in response.content.decode()
        assert not webhook.deliveries.exists()

    def test_the_test_event_says_how_it_went(self, signed_in, owner, enabled, delivered):
        webhook = WebhookFactory(owner=owner)

        response = signed_in.post(reverse("webhooks:webhook-test", args=[webhook.pk]), follow=True)

        assert "Test event delivered" in response.content.decode()
        assert webhook.deliveries.get().state == DeliveryState.DELIVERED

    def test_the_page_lists_the_deliveries_and_hides_the_queued_events(self, signed_in, owner):
        webhook = WebhookFactory(owner=owner)
        WebhookDeliveryFactory(webhook=webhook, state=DeliveryState.FAILED, last_error="The receiver answered HTTP 500.")
        WebhookDeliveryFactory(webhook=webhook, state=DeliveryState.QUEUED, event="risks.risk.created")

        response = signed_in.get(webhook.get_absolute_url())

        body = response.content.decode()
        assert "The receiver answered HTTP 500." in body
        assert "risks.risk.created" not in body

    def test_turning_a_webhook_off_cancels_what_it_had_to_send(self, signed_in, owner):
        webhook = WebhookFactory(owner=owner)
        pending = WebhookDeliveryFactory(webhook=webhook, state=DeliveryState.PENDING)

        signed_in.post(reverse("webhooks:webhook-update", args=[webhook.pk]), {
            "name": webhook.name, "url": webhook.url, "actions": webhook.actions,
        })

        pending.refresh_from_db()
        assert pending.state == DeliveryState.FAILED

    def test_a_deletion(self, signed_in, owner):
        webhook = WebhookFactory(owner=owner)

        response = signed_in.post(reverse("webhooks:webhook-delete", args=[webhook.pk]))

        assert response.status_code == 302
        assert not Webhook.objects.exists()

    def test_without_the_permission_the_register_is_refused(self, client):
        client.force_login(_holder())

        for name in ("webhook-list", "webhook-table-body", "webhook-create"):
            assert client.get(reverse(f"webhooks:{name}")).status_code == 302

    def test_the_menu_names_the_register(self, signed_in):
        response = signed_in.get(reverse("webhooks:webhook-list"))

        assert reverse("webhooks:webhook-list") in response.content.decode()


class TestTheRestApi:
    @pytest.fixture
    def api(self, owner):
        client = APIClient()
        client.force_authenticate(owner)
        return client

    def test_a_creation_answers_the_secret_once(self, api, owner):
        response = api.post("/api/v1/webhooks/", {
            "name": "SIEM", "url": "https://siem.example.com/in", "actions": ["updated", "created"],
        }, format="json")

        assert response.status_code == 201, response.content
        data = response.json()["data"]
        webhook = Webhook.objects.get()
        assert data["secret"] == webhook.secret
        assert webhook.owner == owner
        assert webhook.actions == ["created", "updated"]
        read = api.get(f"/api/v1/webhooks/{webhook.pk}/").json()["data"]
        assert "secret" not in read and read["secret_hint"] == webhook.secret[-4:]

    def test_an_address_cairn_does_not_send_to_is_refused(self, api):
        response = api.post("/api/v1/webhooks/", {
            "name": "Metadata", "url": "https://169.254.169.254/latest", "actions": ["created"],
        }, format="json")

        assert response.status_code == 400

    def test_the_list_holds_the_own_webhooks_only(self, api, owner):
        mine = WebhookFactory(owner=owner)
        theirs = WebhookFactory()

        listed = [row["id"] for row in api.get("/api/v1/webhooks/").json()["data"]]

        assert listed == [str(mine.pk)]
        assert api.get(f"/api/v1/webhooks/{theirs.pk}/").status_code == 404
        assert api.post(f"/api/v1/webhooks/{theirs.pk}/rotate-secret/").status_code == 404

    def test_a_rotation_answers_the_new_secret(self, api, owner):
        webhook = WebhookFactory(owner=owner)

        secret = api.post(f"/api/v1/webhooks/{webhook.pk}/rotate-secret/").json()["data"]["secret"]

        webhook.refresh_from_db()
        assert secret == webhook.secret

    def test_the_deliveries(self, api, owner):
        webhook = WebhookFactory(owner=owner)
        WebhookDeliveryFactory(webhook=webhook, state=DeliveryState.DELIVERED)
        WebhookDeliveryFactory(webhook=webhook, state=DeliveryState.QUEUED)

        rows = api.get(f"/api/v1/webhooks/{webhook.pk}/deliveries/").json()["data"]

        assert [row["state"] for row in rows] == ["delivered"]

    def test_the_test_event_is_refused_while_webhooks_are_off(self, api, owner):
        webhook = WebhookFactory(owner=owner)

        assert api.post(f"/api/v1/webhooks/{webhook.pk}/test/").status_code == 409

    def test_the_catalogue_of_the_events(self, api):
        events = api.get("/api/v1/webhooks/events/").json()["data"]

        assert "context.issue.transitioned" in events

    def test_without_the_permission_nothing_is_read(self):
        client = APIClient()
        client.force_authenticate(_holder())

        assert client.get("/api/v1/webhooks/").status_code == 403


class TestTheMcpServer:
    def _call(self, user, tool, arguments):
        server = McpServer()
        register_all_tools(server)
        result = server.handle_request(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments},
        }), user)
        return json.loads(result["result"]["content"][0]["text"])

    def test_a_webhook_is_created_for_the_caller_with_its_secret(self, owner):
        created = self._call(owner, "create_webhook", {
            "name": "SIEM", "url": "https://siem.example.com/in", "actions": [WebhookAction.CREATED],
        })

        webhook = Webhook.objects.get()
        assert created["secret"] == webhook.secret
        assert webhook.owner == owner

    def test_the_list_holds_the_own_webhooks_only(self, owner):
        mine = WebhookFactory(owner=owner)
        theirs = WebhookFactory()

        listed = self._call(owner, "list_webhooks", {})

        assert [row["id"] for row in listed["items"]] == [str(mine.pk)]
        assert "error" in self._call(owner, "get_webhook", {"id": str(theirs.pk)})
        assert "error" in self._call(owner, "delete_webhook", {"id": str(theirs.pk)})
        assert Webhook.objects.filter(pk=theirs.pk).exists()

    def test_an_update_and_a_deletion(self, owner):
        webhook = WebhookFactory(owner=owner)

        updated = self._call(owner, "update_webhook", {"id": str(webhook.pk), "is_active": False})
        assert updated["is_active"] is False

        self._call(owner, "delete_webhook", {"id": str(webhook.pk)})
        assert not Webhook.objects.exists()

    def test_an_address_cairn_does_not_send_to_is_refused(self, owner):
        answer = self._call(owner, "create_webhook", {
            "name": "Loopback", "url": "https://127.0.0.1/in", "actions": ["created"],
        })

        assert "error" in answer
        assert not Webhook.objects.exists()

    def test_the_deliveries_and_the_events(self, owner):
        webhook = WebhookFactory(owner=owner)
        WebhookDeliveryFactory(webhook=webhook, state=DeliveryState.FAILED)

        deliveries = self._call(owner, "list_webhook_deliveries", {"webhook_id": str(webhook.pk)})
        events = self._call(owner, "list_webhook_events", {})

        assert [row["state"] for row in deliveries["items"]] == ["failed"]
        assert "risks.risk.created" in events["items"]

    def test_without_the_permission_nothing_is_read(self):
        assert "error" in self._call(_holder(), "list_webhooks", {})
