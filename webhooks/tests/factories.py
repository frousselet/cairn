# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import factory

from accounts.tests.factories import UserFactory
from webhooks.constants import WebhookAction
from webhooks.models import Webhook, WebhookDelivery


class WebhookFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Webhook

    name = factory.Sequence(lambda n: f"Receiver {n}")
    url = "https://hooks.example.com/cairn"
    modules = factory.LazyFunction(list)
    actions = factory.LazyFunction(lambda: list(WebhookAction.values))
    owner = factory.SubFactory(UserFactory, is_superuser=True)


class WebhookDeliveryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = WebhookDelivery

    webhook = factory.SubFactory(WebhookFactory)
    event = "context.issue.updated"
    model_label = "context.Issue"
    entity_id = factory.Faker("uuid4")
    payload = factory.LazyFunction(lambda: {"event": "context.issue.updated", "data": {}})
