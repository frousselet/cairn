# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Sending the events : the checks before a delivery leaves, its signature, its retries.

One pass (:func:`run`) does three things :

1. **settles** the queued events old enough for the change that made them to
   be written whole : an event is kept when the owner of the webhook is
   active, holds the permission that reads the record and reaches it through
   their scopes; any other is deleted without a trace;
2. **sends** the deliveries that are due, each signed with the secret of its
   webhook (``Cairn-Signature: t=<timestamp>,v1=<HMAC-SHA256 of
   "<timestamp>.<body>">``). A response in the 2xx range delivers; anything
   else, a redirection included, is a failure retried after
   ``RETRY_DELAYS``, and the last failure is kept on the delivery;
3. **prunes** the deliveries older than ``WEBHOOKS_RETENTION_DAYS``.

The address is checked before every attempt, not only when it is typed : it
must use HTTPS (unless ``WEBHOOKS_ALLOW_HTTP``), carry no credentials, and
every address its name resolves to must be a public one (unless
``WEBHOOKS_ALLOW_PRIVATE_NETWORKS``). The connection goes to the address that
was checked, with the name kept for the ``Host`` header and the certificate,
so a name that resolves elsewhere a second later (DNS rebinding) cannot turn
a webhook against the network of the instance. No proxy, no redirection.
"""

import ipaddress
import json
import logging
import socket
import time
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlsplit, urlunsplit

import httpx
from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _

from webhooks import crypto
from webhooks.constants import (
    DELIVERY_HEADER,
    ERROR_MAX_LENGTH,
    EVENT_HEADER,
    LEASE_SECONDS,
    MAX_ATTEMPTS,
    PING_EVENT,
    RETRY_DELAYS,
    SETTLE_SECONDS,
    SIGNATURE_HEADER,
    DeliveryState,
)

logger = logging.getLogger(__name__)

#: Deliveries settled, then sent, in one pass at most : the rest waits for the next.
BATCH_SIZE = 100


class TargetRefused(Exception):
    """The address of a webhook is not one Cairn sends to.

    ``detail`` is the sentence shown to the person : written here for them,
    never an exception message, a resolver error or an internal address
    (CodeQL ``py/stack-trace-exposure``). What helps the operator more goes to
    the log.
    """

    def __init__(self, detail):
        super().__init__(detail)
        self.detail = detail


#: What an attempt that never got an answer records, by the kind of failure :
#: the person reads why, the exception itself only reaches the log.
NETWORK_FAILURES = (
    (httpx.TimeoutException, "The receiver did not answer in time."),
    (httpx.ConnectError, "The receiver could not be reached."),
    (httpx.RemoteProtocolError, "The receiver closed the connection without answering."),
)
NETWORK_FAILURE = "The connection to the receiver failed."


class WebhooksDisabled(Exception):
    """``WEBHOOKS_ENABLED`` is off : nothing leaves the instance."""


# ── The address ─────────────────────────────────────────────────────────────


def _allowed_schemes():
    return ("https", "http") if getattr(settings, "WEBHOOKS_ALLOW_HTTP", False) else ("https",)


def _is_public(address):
    ip = ipaddress.ip_address(address)
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return ip.is_global and not ip.is_multicast


def check_address(url):
    """Refuse an address that is not one Cairn sends to, from what it says alone.

    The form, the REST API and the MCP tool call it as the address is typed;
    :func:`resolve_target` adds what only the network can tell, before each
    attempt. Raises :class:`TargetRefused` with a sentence for the person.
    """
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise TargetRefused(_("Enter a valid address.")) from exc
    if parts.scheme.lower() not in _allowed_schemes():
        raise TargetRefused(_("The address must start with https://."))
    if parts.username or parts.password:
        raise TargetRefused(_("The address must not hold a user name or a password : the signature proves the sender."))
    host = parts.hostname
    if not host:
        raise TargetRefused(_("Enter a valid address."))
    if parts.fragment:
        raise TargetRefused(_("The address must not end with a fragment (#...)."))
    if not getattr(settings, "WEBHOOKS_ALLOW_PRIVATE_NETWORKS", False):
        literal = None
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            pass
        if host.lower() == "localhost" or host.lower().endswith(".localhost") or (
            literal is not None and not _is_public(str(literal))
        ):
            raise TargetRefused(_("The address must be reachable on the internet : a private or local network is refused."))
    return parts, port


@dataclass(frozen=True)
class Target:
    """Where an attempt connects : the checked address, and the name it stands for."""

    url: str
    host_header: str
    hostname: str
    https: bool


def _resolve(host, port):
    """Every address ``host`` resolves to. Replaced in the tests."""
    return sorted({info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})


def resolve_target(url):
    """The address to connect to for ``url``, checked on the network. Raises :class:`TargetRefused`."""
    parts, port = check_address(url)
    scheme = parts.scheme.lower()
    host = parts.hostname.encode("idna").decode("ascii") if not parts.hostname.isascii() else parts.hostname
    port = port or (443 if scheme == "https" else 80)
    try:
        addresses = _resolve(host, port)
    except (OSError, UnicodeError) as exc:
        logger.warning("Webhook address %s does not resolve : %s", host, exc)
        raise TargetRefused(f"The name {host} does not resolve.") from exc
    if not addresses:
        raise TargetRefused(f"The name {host} does not resolve.")
    if not getattr(settings, "WEBHOOKS_ALLOW_PRIVATE_NETWORKS", False):
        private = [address for address in addresses if not _is_public(address)]
        if private:
            # The address itself is not told : it would map the private network
            # of the instance for whoever subscribes a name.
            logger.warning("Webhook address %s resolves to the non-public address %s", host, private[0])
            raise TargetRefused(f"The name {host} resolves to an address that is not public.")
    address = addresses[0]
    netloc = f"[{address}]:{port}" if ":" in address else f"{address}:{port}"
    host_header = host if parts.port is None else f"{host}:{parts.port}"
    return Target(
        url=urlunsplit((scheme, netloc, parts.path or "/", parts.query, "")),
        host_header=host_header,
        hostname=host,
        https=scheme == "https",
    )


def post(url, body, headers, transport=None):
    """POST ``body`` to ``url`` and return the status code of the response; its body is not read."""
    target = resolve_target(url)
    extensions = {"sni_hostname": target.hostname} if target.https else {}
    with httpx.Client(
        transport=transport,
        timeout=float(getattr(settings, "WEBHOOKS_TIMEOUT_SECONDS", 10)),
        follow_redirects=False,
        trust_env=False,
    ) as client:
        request = client.build_request(
            "POST", target.url, content=body, headers={**headers, "Host": target.host_header},
            extensions=extensions,
        )
        response = client.send(request, stream=True)
        try:
            return response.status_code
        finally:
            response.close()


# ── Who may receive what ────────────────────────────────────────────────────


def owner_may_read(webhook, namespace, record):
    """Whether the owner of ``webhook`` may read ``record`` of ``namespace`` (``context.issue``)."""
    from core.scoping import user_can_reach

    owner = webhook.owner
    if not (webhook.is_active and owner.is_active):
        return False
    if not owner.is_superuser and not owner.has_perm(f"{namespace}.read"):
        return False
    return user_can_reach(owner, record)


def _settles(row):
    """Whether a queued delivery may leave : the reach of its owner, read now."""
    from django.apps import apps

    webhook = row.webhook
    namespace = row.event.rsplit(".", 1)[0]
    if row.reach_checked:
        owner = webhook.owner
        return webhook.is_active and owner.is_active and (
            owner.is_superuser or owner.has_perm(f"{namespace}.read")
        )
    try:
        model = apps.get_model(row.model_label)
    except (LookupError, ValueError):
        return False
    record = model._base_manager.filter(pk=row.entity_id).first()
    if record is None:
        return False
    return owner_may_read(webhook, namespace, record)


def settle_queued(now=None):
    """Turn the queued events old enough into pending deliveries, or drop them. Returns the count kept."""
    from webhooks.models import WebhookDelivery

    now = now or timezone.now()
    rows = (
        WebhookDelivery.objects.filter(
            state=DeliveryState.QUEUED, created_at__lte=now - timedelta(seconds=SETTLE_SECONDS),
        )
        .select_related("webhook__owner")
        .order_by("created_at")[: BATCH_SIZE * 5]
    )
    kept = 0
    for row in rows:
        queued = WebhookDelivery.objects.filter(pk=row.pk, state=DeliveryState.QUEUED)
        if _settles(row):
            kept += queued.update(state=DeliveryState.PENDING, next_attempt_at=now)
        else:
            queued.delete()
    return kept


# ── Sending ─────────────────────────────────────────────────────────────────


def body_of(payload):
    """The bytes that are signed and sent : compact JSON, keys sorted."""
    return json.dumps(payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8")


def _user_agent():
    version = (getattr(settings, "APP_VERSION", "") or "").lstrip("v")
    return f"Cairn-Webhooks/{version}" if version else "Cairn-Webhooks"


def attempt(row, transport=None, *, retry=True, check_active=True):
    """Make one attempt of ``row`` and record how it went. Returns the row."""
    webhook = row.webhook
    now = timezone.now()
    if check_active and not (webhook.is_active and webhook.owner.is_active):
        from webhooks.models import TURNED_OFF

        return _fail(row, now, None, TURNED_OFF, retry=False)
    try:
        secret = webhook.secret
    except crypto.UnreadableSecret:
        return _fail(
            row, now, None,
            "The secret of the webhook cannot be read with the SECRET_KEY of this instance : rotate the secret.",
            retry=False,
        )
    body = body_of(row.payload)
    timestamp = int(time.time())
    headers = {
        "Content-Type": "application/json",
        "User-Agent": _user_agent(),
        EVENT_HEADER: row.event,
        DELIVERY_HEADER: str(row.pk),
        SIGNATURE_HEADER: crypto.signature_header(secret, timestamp, body),
    }
    try:
        status = post(webhook.url, body, headers, transport)
    except TargetRefused as exc:
        return _fail(row, now, None, str(exc.detail), retry=retry)
    except httpx.HTTPError as exc:
        logger.warning("Webhook delivery %s : %s: %s", row.pk, type(exc).__name__, exc)
        reason = next((text for kind, text in NETWORK_FAILURES if isinstance(exc, kind)), NETWORK_FAILURE)
        return _fail(row, now, None, reason, retry=retry)
    if 200 <= status < 300:
        row.attempts += 1
        row.state = DeliveryState.DELIVERED
        row.last_status_code = status
        row.last_error = ""
        row.delivered_at = now
        row.next_attempt_at = None
        row.leased_until = None
        row.save(update_fields=[
            "attempts", "state", "last_status_code", "last_error", "delivered_at", "next_attempt_at", "leased_until",
        ])
        return row
    return _fail(row, now, status, f"The receiver answered HTTP {status}.", retry=retry)


def _fail(row, now, status, error, *, retry):
    row.attempts += 1
    row.last_status_code = status
    row.last_error = error[:ERROR_MAX_LENGTH]
    row.leased_until = None
    if retry and row.attempts < MAX_ATTEMPTS:
        row.state = DeliveryState.PENDING
        row.next_attempt_at = now + timedelta(seconds=RETRY_DELAYS[row.attempts - 1])
    else:
        row.state = DeliveryState.FAILED
        row.next_attempt_at = None
    row.save(update_fields=["attempts", "last_status_code", "last_error", "leased_until", "state", "next_attempt_at"])
    logger.warning(
        "Webhook delivery %s (%s) to webhook %s failed, attempt %d : %s",
        row.pk, row.event, row.webhook_id, row.attempts, row.last_error,
    )
    return row


def deliver_due(now=None, transport=None):
    """Send the pending deliveries that are due. Returns how many were attempted."""
    from webhooks.models import WebhookDelivery

    now = now or timezone.now()
    free = Q(leased_until__isnull=True) | Q(leased_until__lt=now)
    due = list(
        WebhookDelivery.objects.filter(state=DeliveryState.PENDING, next_attempt_at__lte=now)
        .filter(free)
        .order_by("next_attempt_at")
        .values_list("pk", flat=True)[:BATCH_SIZE]
    )
    attempted = 0
    for pk in due:
        # Claimed one at a time, just before it is sent : two workers never
        # send the same delivery, and the lease covers one attempt only.
        claimed = WebhookDelivery.objects.filter(pk=pk, state=DeliveryState.PENDING).filter(
            Q(leased_until__isnull=True) | Q(leased_until__lt=timezone.now())
        ).update(leased_until=timezone.now() + timedelta(seconds=LEASE_SECONDS))
        if not claimed:
            continue
        row = WebhookDelivery.objects.select_related("webhook__owner").get(pk=pk)
        attempt(row, transport)
        attempted += 1
    return attempted


def prune(now=None):
    """Delete the deliveries done for longer than ``WEBHOOKS_RETENTION_DAYS``. Returns the count."""
    from webhooks.models import WebhookDelivery

    now = now or timezone.now()
    cutoff = now - timedelta(days=int(getattr(settings, "WEBHOOKS_RETENTION_DAYS", 30)))
    deleted, _per_model = WebhookDelivery.objects.filter(
        state__in=[DeliveryState.DELIVERED, DeliveryState.FAILED], created_at__lt=cutoff,
    ).delete()
    return deleted


def run(now=None, transport=None):
    """One pass of the worker : settle, send, prune. Returns what it did."""
    if not getattr(settings, "WEBHOOKS_ENABLED", False):
        return {"settled": 0, "attempted": 0, "pruned": 0}
    return {
        "settled": settle_queued(now),
        "attempted": deliver_due(now, transport),
        "pruned": prune(now),
    }


def send_test_event(webhook, user, transport=None):
    """Send the ``ping`` event to ``webhook`` now, once, and return its delivery.

    For the person setting the receiver up : it carries no record, is sent
    whether the webhook is active or not, and is not retried.
    """
    from webhooks.models import WebhookDelivery

    if not getattr(settings, "WEBHOOKS_ENABLED", False):
        raise WebhooksDisabled
    now = timezone.now()
    row = WebhookDelivery(
        webhook=webhook, event=PING_EVENT, state=DeliveryState.PENDING, reach_checked=True, next_attempt_at=now,
        leased_until=now + timedelta(seconds=LEASE_SECONDS),
    )
    row.payload = {
        "id": str(row.pk),
        "event": PING_EVENT,
        "created_at": now.isoformat(),
        "data": {
            "webhook_id": str(webhook.pk),
            "name": webhook.name,
            "actor": {"id": str(user.pk), "name": user.display_name},
        },
    }
    row.save()
    return attempt(row, transport, retry=False, check_active=False)
