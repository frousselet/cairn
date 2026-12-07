# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The words of the webhooks : the events a subscription chooses, the states
of a delivery and how long a failed one waits before the next attempt."""

from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy


class WebhookAction(models.TextChoices):
    """What happened to a record. The event is ``<module>.<entity>.<action>``."""

    CREATED = "created", pgettext_lazy("webhook event", "Created")
    UPDATED = "updated", pgettext_lazy("webhook event", "Updated")
    DELETED = "deleted", pgettext_lazy("webhook event", "Deleted")
    TRANSITIONED = "transitioned", pgettext_lazy("webhook event", "Moved to another lifecycle step")


class DeliveryState(models.TextChoices):
    """Where a delivery stands.

    ``queued`` is the event as it was captured, before Cairn checked that the
    owner of the subscription may read the record : it is never shown, and is
    dropped when they may not. ``pending`` waits for its next attempt.
    """

    QUEUED = "queued", _("Queued")
    PENDING = "pending", pgettext_lazy("webhook delivery", "Pending")
    DELIVERED = "delivered", _("Delivered")
    FAILED = "failed", pgettext_lazy("webhook delivery", "Failed")


#: The event sent by *Send a test event* : it carries no record.
PING_EVENT = "ping"

#: Seconds before each new attempt of a delivery that failed : one minute, five
#: minutes, half an hour, two hours, twelve hours. After the last one the
#: delivery is failed for good : six attempts in about fifteen hours.
RETRY_DELAYS = (60, 5 * 60, 30 * 60, 2 * 60 * 60, 12 * 60 * 60)
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1

#: Seconds an event waits before it is checked and sent. A record is saved
#: before its scopes are : the reach of the subscriber is read once the whole
#: change is written.
SETTLE_SECONDS = 2

#: Seconds a worker holds a delivery while it sends it, so that two workers
#: never send the same one. Longer than the timeout of an attempt.
LEASE_SECONDS = 120

#: The most characters of an error kept on a delivery.
ERROR_MAX_LENGTH = 500

#: The header that carries the signature, and the one naming the event.
SIGNATURE_HEADER = "Cairn-Signature"
EVENT_HEADER = "Cairn-Event"
DELIVERY_HEADER = "Cairn-Delivery"
