# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""What happens to a record, written down for the webhooks that receive it.

Every domain record (``BaseModel``) emits four events : ``created``,
``updated``, ``deleted``, and ``transitioned`` when it moves to another step
of its lifecycle. The event is named ``<module>.<entity>.<action>``
(``context.issue.updated``) after the permission that reads the record.

Nothing is sent from here. An event is written as a *queued* delivery for
each active webhook that receives it, in the transaction of the change : a
change rolled back takes its events with it. The worker (``delivery.py``)
checks the reach of the owner once the whole change is written (a record is
saved before its scopes are), then signs and sends.

A change of the many-to-many relations of a record (its scopes, its links)
is an ``updated``. Several saves of one record in one change are one event :
a record queued for a webhook is not queued again, and the save that a
lifecycle transition makes is folded into its ``transitioned`` event. A deletion checks the reach
of each owner on the spot, while the record and its scopes still exist.

With ``WEBHOOKS_ENABLED`` off, the receivers return before reading anything.
"""

import logging
from functools import lru_cache
from urllib.parse import urljoin

from django.conf import settings
from django.db import transaction
from django.db.models.signals import m2m_changed, post_save, pre_delete
from django.utils import timezone

from webhooks.constants import DeliveryState, WebhookAction

logger = logging.getLogger(__name__)


def module_choices():
    """The modules a webhook may choose : those of the domain records, in menu order."""
    from accounts.constants import MODULE_LABELS

    return [(code, label) for code, label in MODULE_LABELS.items() if code != "system"]


@lru_cache(maxsize=1)
def _read_permissions():
    from accounts.constants import get_all_permissions

    return frozenset(codename for codename, *_rest in get_all_permissions() if codename.endswith(".read"))


def entity_type(instance):
    """``context.issue`` for an issue, or ``None`` for a record that emits no event.

    A record emits events when it is a domain record and a permission reads
    it : that permission is what the owner of a webhook must hold.
    """
    from context.models.base import BaseModel

    if not isinstance(instance, BaseModel):
        return None
    namespace = instance.workflow_perm_namespace
    module = namespace.split(".", 1)[0]
    if module == "system" or f"{namespace}.read" not in _read_permissions():
        return None
    return namespace


def event_types():
    """Every event a webhook may receive, sorted : ``assets.essential_asset.created``..."""
    from django.apps import apps

    from context.models.base import BaseModel

    namespaces = set()
    for model in apps.get_models():
        if not issubclass(model, BaseModel):
            continue
        try:
            namespace = entity_type(model())
        except Exception:  # noqa: BLE001 - a model that cannot be built bare emits under its default name
            namespace = None
        if namespace:
            namespaces.add(namespace)
    return sorted(f"{namespace}.{action}" for namespace in namespaces for action in WebhookAction.values)


def _actor_of_the_request():
    """Who made the change : the user of the request being served, if any.

    The same thread-local the audit trail reads (``HistoryRequestMiddleware``).
    A change made by a command or a scheduled job has no actor.
    """
    from simple_history.models import HistoricalRecords

    request = getattr(HistoricalRecords.context, "request", None)
    return _actor(getattr(request, "user", None))


def _actor(user):
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    return {"id": str(user.pk), "name": user.display_name}


def _url_of(instance):
    getter = getattr(instance, "get_absolute_url", None)
    if getter is None:
        return None
    try:
        path = getter()
    except Exception:  # noqa: BLE001 - a record whose page needs a missing parent has no address
        return None
    base = (getattr(settings, "SITE_URL", "") or "").strip()
    return urljoin(base.rstrip("/") + "/", path.lstrip("/")) if base else path


def build_payload(delivery_id, event, instance, namespace, action, *, actor, transition=None, at=None):
    """The body of a delivery : thin on purpose.

    It names the record and what happened to it; the receiver reads the record
    itself through the REST API, with its own token and its own reach.
    """
    data = {
        "entity_type": namespace,
        "entity_id": str(instance.pk),
        "reference": getattr(instance, "reference", "") or "",
        "label": str(instance)[:255],
        "action": action,
        "actor": actor,
    }
    if transition is not None:
        data["transition"] = transition
    if action != WebhookAction.DELETED:
        data["url"] = _url_of(instance)
    return {
        "id": str(delivery_id),
        "event": event,
        "created_at": (at or timezone.now()).isoformat(),
        "data": data,
    }


def _receivers(module, action=None):
    """The active webhooks of ``module``, those receiving ``action`` when given."""
    from webhooks.models import Webhook

    return [
        webhook
        for webhook in Webhook.objects.filter(is_active=True).select_related("owner")
        if (not webhook.modules or module in webhook.modules) and (action is None or action in webhook.actions)
    ]


def capture(instance, action, *, actor=None, transition=None):
    """Queue the event ``action`` of ``instance`` for every webhook receiving it."""
    if not getattr(settings, "WEBHOOKS_ENABLED", False):
        return
    namespace = entity_type(instance)
    if namespace is None:
        return
    try:
        with transaction.atomic():
            _queue(instance, namespace, action, actor=actor, transition=transition)
    except Exception:  # noqa: BLE001 - an event that cannot be written never fails the change itself
        logger.exception("Webhook event %s.%s of %s could not be queued.", namespace, action, instance.pk)


def _queue(instance, namespace, action, *, actor, transition):
    from webhooks.models import WebhookDelivery

    webhooks = _receivers(namespace.split(".", 1)[0], action)
    if not webhooks:
        return
    model_label = instance._meta.label
    entity_id = str(instance.pk)
    event = f"{namespace}.{action}"
    queued = {}
    for pk, webhook_id, queued_event in WebhookDelivery.objects.filter(
        webhook__in=webhooks, state=DeliveryState.QUEUED, model_label=model_label, entity_id=entity_id,
    ).values_list("pk", "webhook_id", "event"):
        queued.setdefault(webhook_id, []).append((pk, queued_event))
    now = timezone.now()
    rows = []
    for webhook in webhooks:
        waiting = queued.get(webhook.pk, [])
        if action == WebhookAction.UPDATED and waiting:
            # The record is already on its way to this webhook : the receiver
            # reads it as it is when it gets the event.
            continue
        if action == WebhookAction.TRANSITIONED:
            folded = next((pk for pk, name in waiting if name == f"{namespace}.{WebhookAction.UPDATED}"), None)
            if folded is not None:
                # The save the transition made is the transition.
                WebhookDelivery.objects.filter(pk=folded).update(
                    event=event,
                    payload=build_payload(folded, event, instance, namespace, action,
                                          actor=actor, transition=transition, at=now),
                )
                continue
        row = WebhookDelivery(webhook=webhook, event=event, model_label=model_label, entity_id=entity_id)
        row.payload = build_payload(row.pk, event, instance, namespace, action,
                                    actor=actor, transition=transition, at=now)
        rows.append(row)
    if rows:
        WebhookDelivery.objects.bulk_create(rows)


def capture_deletion(instance):
    """Queue the deletion of ``instance``, its reach checked while it still exists.

    The events already queued for the record are settled at the same time :
    kept for an owner who may read the record, dropped for another, since the
    record will be gone when the worker comes to check them.
    """
    if not getattr(settings, "WEBHOOKS_ENABLED", False):
        return
    namespace = entity_type(instance)
    if namespace is None:
        return
    try:
        with transaction.atomic():
            _queue_deletion(instance, namespace)
    except Exception:  # noqa: BLE001 - an event that cannot be written never fails the deletion itself
        logger.exception("Webhook event %s.deleted of %s could not be queued.", namespace, instance.pk)


def _queue_deletion(instance, namespace):
    from webhooks.delivery import owner_may_read
    from webhooks.models import WebhookDelivery

    webhooks = _receivers(namespace.split(".", 1)[0])
    if not webhooks:
        return
    model_label = instance._meta.label
    entity_id = str(instance.pk)
    event = f"{namespace}.{WebhookAction.DELETED}"
    actor = _actor_of_the_request()
    now = timezone.now()
    rows = []
    for webhook in webhooks:
        queued = WebhookDelivery.objects.filter(
            webhook=webhook, state=DeliveryState.QUEUED, model_label=model_label, entity_id=entity_id,
        )
        if not owner_may_read(webhook, namespace, instance):
            queued.delete()
            continue
        queued.update(reach_checked=True)
        if WebhookAction.DELETED in webhook.actions:
            row = WebhookDelivery(
                webhook=webhook, event=event, model_label=model_label, entity_id=entity_id, reach_checked=True,
            )
            row.payload = build_payload(row.pk, event, instance, namespace, WebhookAction.DELETED,
                                        actor=actor, at=now)
            rows.append(row)
    if rows:
        WebhookDelivery.objects.bulk_create(rows)


# ── Signal receivers ────────────────────────────────────────────────────────


def _on_save(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    capture(
        instance,
        WebhookAction.CREATED if created else WebhookAction.UPDATED,
        actor=_actor_of_the_request(),
    )


def _on_delete(sender, instance, **kwargs):
    capture_deletion(instance)


def _on_relations(sender, instance, action, reverse, model, pk_set, **kwargs):
    """A record whose many-to-many relations change is updated : its scopes, its links."""
    if action not in ("post_add", "post_remove", "post_clear"):
        return
    if not getattr(settings, "WEBHOOKS_ENABLED", False):
        return
    actor = _actor_of_the_request()
    if not reverse:
        capture(instance, WebhookAction.UPDATED, actor=actor)
        return
    # Changed from the other side (``scope.issues.add(issue)``) : the records
    # named are the ones updated.
    for record in model._base_manager.filter(pk__in=pk_set or ()):
        capture(record, WebhookAction.UPDATED, actor=actor)


def _on_lifecycle_event(sender, instance, created, raw=False, **kwargs):
    if raw or not created or not instance.from_step:
        return
    if not getattr(settings, "WEBHOOKS_ENABLED", False):
        return
    model = instance.content_type.model_class()
    if model is None:
        return
    record = model._base_manager.filter(pk=instance.object_id).first()
    if record is None:
        return
    capture(
        record,
        WebhookAction.TRANSITIONED,
        actor=_actor(instance.actor),
        transition={"from": instance.from_step, "to": instance.to_step, "comment": instance.comment},
    )


def connect():
    """Listen to the saves and deletions of every domain record, and to the lifecycle events.

    One receiver per model rather than one for all : a receiver without a
    sender would deny every model of the project Django's fast deletion.
    """
    from django.apps import apps

    from context.models.base import BaseModel
    from core.models import LifecycleEvent

    for model in apps.get_models():
        if not issubclass(model, BaseModel):
            continue
        label = model._meta.label
        post_save.connect(_on_save, sender=model, dispatch_uid=f"webhooks.save.{label}")
        pre_delete.connect(_on_delete, sender=model, dispatch_uid=f"webhooks.delete.{label}")
        for field in model._meta.local_many_to_many:
            through = field.remote_field.through
            m2m_changed.connect(
                _on_relations, sender=through, dispatch_uid=f"webhooks.relations.{through._meta.label}",
            )
    post_save.connect(_on_lifecycle_event, sender=LifecycleEvent, dispatch_uid="webhooks.lifecycle_event")
