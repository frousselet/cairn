# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""How a delivery leaves : signed, to a checked address, retried, then kept for a while."""

import hashlib
import hmac
import json
from datetime import timedelta

import httpx
import pytest
from django.core.management import call_command
from django.utils import timezone

from webhooks import crypto, delivery
from webhooks.constants import MAX_ATTEMPTS, RETRY_DELAYS, DeliveryState
from webhooks.models import WebhookDelivery
from webhooks.tests.factories import WebhookDeliveryFactory, WebhookFactory

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("enabled")]

PUBLIC = "93.184.215.14"


@pytest.fixture(autouse=True)
def dns(monkeypatch):
    """Every name resolves to a public address, unless a test says otherwise."""
    answers = {}

    def resolve(host, port):
        return answers.get(host, [PUBLIC])

    monkeypatch.setattr(delivery, "_resolve", resolve)
    return answers


class Receiver:
    """A receiver answering ``status`` and keeping what it got."""

    def __init__(self, status=200):
        self.status = status
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        return httpx.Response(self.status)

    @property
    def transport(self):
        return httpx.MockTransport(self)


def _due(**kwargs):
    return WebhookDeliveryFactory(state=DeliveryState.PENDING, next_attempt_at=timezone.now(), **kwargs)


class TestTheSignature:
    def test_a_delivery_is_signed_with_the_secret_of_its_webhook(self):
        webhook = WebhookFactory()
        secret = webhook.rotate_secret()
        row = _due(webhook=webhook, payload={"event": "context.issue.updated", "data": {"entity_id": "1"}})
        receiver = Receiver()

        delivery.deliver_due(transport=receiver.transport)

        request = receiver.requests[0]
        body = request.content
        assert json.loads(body) == row.payload
        timestamp, signature = (part.split("=", 1)[1] for part in request.headers["Cairn-Signature"].split(","))
        expected = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
        assert hmac.compare_digest(signature, expected)
        assert request.headers["Cairn-Event"] == "context.issue.updated"
        assert request.headers["Cairn-Delivery"] == str(row.pk)

    def test_the_connection_goes_to_the_checked_address_under_the_name(self):
        _due(webhook=WebhookFactory(url="https://hooks.example.com:8443/in?x=1"))
        receiver = Receiver()

        delivery.deliver_due(transport=receiver.transport)

        request = receiver.requests[0]
        assert str(request.url) == f"https://{PUBLIC}:8443/in?x=1"
        assert request.headers["Host"] == "hooks.example.com:8443"
        assert request.extensions["sni_hostname"] == "hooks.example.com"

    def test_the_secret_is_stored_encrypted(self):
        webhook = WebhookFactory()
        secret = webhook.rotate_secret()

        assert secret.startswith("whsec_")
        assert secret not in webhook.secret_encrypted
        assert webhook.secret == secret
        assert webhook.secret_hint == secret[-4:]

    def test_a_previous_secret_key_still_reads_the_secret(self, settings):
        webhook = WebhookFactory()
        secret = webhook.rotate_secret()
        settings.SECRET_KEY_FALLBACKS = [settings.SECRET_KEY]
        settings.SECRET_KEY = "another key, rotated the documented way"

        assert webhook.secret == secret

    def test_a_secret_no_key_reads_fails_the_delivery(self, settings):
        row = _due()
        settings.SECRET_KEY = "a key the secret was not encrypted with"
        receiver = Receiver()

        delivery.deliver_due(transport=receiver.transport)

        row.refresh_from_db()
        assert receiver.requests == []
        assert row.state == DeliveryState.FAILED
        assert "rotate the secret" in row.last_error


class TestTheAddress:
    @pytest.mark.parametrize("url", [
        "http://hooks.example.com/in",
        "https://user:pass@hooks.example.com/in",
        "https://localhost/in",
        "https://127.0.0.1/in",
        "https://10.0.0.8/in",
        "https://[::1]/in",
        "https://169.254.169.254/latest/meta-data",
        "ftp://hooks.example.com/in",
    ])
    def test_an_address_cairn_does_not_send_to_is_refused_as_typed(self, url):
        with pytest.raises(delivery.TargetRefused):
            delivery.check_address(url)

    def test_a_name_resolving_to_a_private_address_is_refused_before_each_attempt(self, dns):
        dns["rebinding.example.com"] = [PUBLIC, "192.168.1.10"]
        row = _due(webhook=WebhookFactory(url="https://rebinding.example.com/in"))
        receiver = Receiver()

        delivery.deliver_due(transport=receiver.transport)

        row.refresh_from_db()
        assert receiver.requests == []
        assert row.state == DeliveryState.PENDING
        assert row.last_error == "The name rebinding.example.com resolves to an address that is not public."
        # The private address is not told to whoever subscribed the name.
        assert "192.168.1.10" not in row.last_error

    def test_an_ipv4_address_mapped_in_ipv6_is_not_public(self, dns):
        dns["mapped.example.com"] = ["::ffff:127.0.0.1"]

        with pytest.raises(delivery.TargetRefused):
            delivery.resolve_target("https://mapped.example.com/in")

    def test_the_operator_may_allow_http_and_private_networks(self, settings, dns):
        settings.WEBHOOKS_ALLOW_HTTP = True
        settings.WEBHOOKS_ALLOW_PRIVATE_NETWORKS = True
        dns["siem.internal"] = ["10.0.0.8"]

        target = delivery.resolve_target("http://siem.internal/in")

        assert target.url == "http://10.0.0.8:80/in"


class TestRetries:
    def test_a_success_delivers(self):
        row = _due()

        delivery.deliver_due(transport=Receiver(204).transport)

        row.refresh_from_db()
        assert (row.state, row.attempts, row.last_status_code) == (DeliveryState.DELIVERED, 1, 204)
        assert row.delivered_at is not None

    def test_a_failure_is_retried_later_and_recorded(self):
        row = _due()

        delivery.deliver_due(transport=Receiver(503).transport)

        row.refresh_from_db()
        assert (row.state, row.attempts, row.last_status_code) == (DeliveryState.PENDING, 1, 503)
        assert row.last_error == "The receiver answered HTTP 503."
        assert row.next_attempt_at - timezone.now() > timedelta(seconds=RETRY_DELAYS[0] - 5)

    def test_a_redirection_is_a_failure(self):
        row = _due()

        delivery.deliver_due(transport=Receiver(302).transport)

        row.refresh_from_db()
        assert row.state == DeliveryState.PENDING

    def test_a_network_error_is_a_failure(self):
        row = _due()

        def refuse(request):
            raise httpx.ConnectError("Connection refused", request=request)

        delivery.deliver_due(transport=httpx.MockTransport(refuse))

        row.refresh_from_db()
        assert row.last_error == "The receiver could not be reached."
        assert "Connection refused" not in row.last_error

    def test_the_last_attempt_fails_for_good(self):
        row = _due(attempts=MAX_ATTEMPTS - 1)

        delivery.deliver_due(transport=Receiver(500).transport)

        row.refresh_from_db()
        assert (row.state, row.attempts, row.next_attempt_at) == (DeliveryState.FAILED, MAX_ATTEMPTS, None)

    def test_a_delivery_not_due_waits(self):
        row = WebhookDeliveryFactory(
            state=DeliveryState.PENDING, next_attempt_at=timezone.now() + timedelta(minutes=5),
        )
        receiver = Receiver()

        delivery.deliver_due(transport=receiver.transport)

        assert receiver.requests == []
        row.refresh_from_db()
        assert row.attempts == 0

    def test_a_delivery_held_by_another_worker_is_left_to_it(self):
        _due(leased_until=timezone.now() + timedelta(minutes=1))
        receiver = Receiver()

        assert delivery.deliver_due(transport=receiver.transport) == 0

        assert receiver.requests == []

    def test_a_webhook_turned_off_cancels_what_it_had_to_send(self):
        row = _due(webhook=WebhookFactory(is_active=False))
        receiver = Receiver()

        delivery.deliver_due(transport=receiver.transport)

        row.refresh_from_db()
        assert receiver.requests == []
        assert row.state == DeliveryState.FAILED


class TestThePass:
    def test_nothing_runs_while_webhooks_are_off(self, settings):
        settings.WEBHOOKS_ENABLED = False
        row = _due()

        assert delivery.run(transport=Receiver().transport) == {"settled": 0, "attempted": 0, "pruned": 0}

        row.refresh_from_db()
        assert row.state == DeliveryState.PENDING

    def test_old_deliveries_are_pruned(self, settings):
        settings.WEBHOOKS_RETENTION_DAYS = 30
        old = WebhookDeliveryFactory(state=DeliveryState.DELIVERED)
        WebhookDelivery.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=31))
        recent = WebhookDeliveryFactory(state=DeliveryState.FAILED)

        assert delivery.prune() == 1

        assert list(WebhookDelivery.objects.values_list("pk", flat=True)) == [recent.pk]

    def test_the_command_runs_one_pass(self, capsys):
        call_command("deliver_webhooks")

        assert "0 delivery attempts" in capsys.readouterr().out


class TestTheTestEvent:
    def test_it_is_sent_at_once_and_not_retried(self):
        webhook = WebhookFactory(is_active=False)
        receiver = Receiver(500)

        row = delivery.send_test_event(webhook, webhook.owner, transport=receiver.transport)

        assert receiver.requests[0].headers["Cairn-Event"] == "ping"
        assert (row.state, row.attempts) == (DeliveryState.FAILED, 1)
        assert json.loads(receiver.requests[0].content)["data"]["webhook_id"] == str(webhook.pk)

    def test_it_is_refused_while_webhooks_are_off(self, settings):
        settings.WEBHOOKS_ENABLED = False
        webhook = WebhookFactory()

        with pytest.raises(delivery.WebhooksDisabled):
            delivery.send_test_event(webhook, webhook.owner, transport=Receiver().transport)


def test_the_signature_helper_matches_the_documented_recipe():
    body = b'{"event":"ping"}'

    assert crypto.signature("whsec_x", 1700000000, body) == hmac.new(
        b"whsec_x", b"1700000000." + body, hashlib.sha256
    ).hexdigest()
