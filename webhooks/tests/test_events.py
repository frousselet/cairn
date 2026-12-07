# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""What a change of a record writes for the webhooks, and who it is kept for."""

from datetime import timedelta

import pytest
from django.db import transaction
from django.utils import timezone

from accounts.models import Permission
from accounts.tests.factories import GroupFactory, UserFactory
from context.models import Issue
from context.tests.factories import IssueFactory, ScopeFactory
from webhooks import delivery, events
from webhooks.constants import DeliveryState, WebhookAction
from webhooks.models import WebhookDelivery
from webhooks.tests.factories import WebhookFactory

pytestmark = pytest.mark.django_db

def _later():
    """A moment after the settle delay : the queued events are checked then."""
    return timezone.now() + timedelta(seconds=10)


def _member_of(scope, *codenames):
    user = UserFactory(is_superuser=False)
    group = GroupFactory()
    group.allowed_scopes.set([scope])
    group.permissions.set(
        Permission.objects.filter(codename__in=codenames) if codenames else Permission.objects.all()
    )
    group.users.add(user)
    return user


class TestOffByDefault:
    def test_nothing_is_written_while_webhooks_are_off(self):
        WebhookFactory()

        IssueFactory()

        assert not WebhookDelivery.objects.exists()

    def test_nothing_is_written_without_a_subscription(self, enabled):
        IssueFactory()

        assert not WebhookDelivery.objects.exists()


@pytest.mark.usefixtures("enabled")
class TestCapture:
    def test_a_creation_is_queued_for_each_webhook_receiving_it(self):
        first, second = WebhookFactory(), WebhookFactory()

        issue = IssueFactory()

        rows = WebhookDelivery.objects.filter(entity_id=str(issue.pk))
        assert {row.webhook_id for row in rows} == {first.pk, second.pk}
        row = rows.first()
        assert row.state == DeliveryState.QUEUED
        assert row.event == "context.issue.created"
        assert row.payload["data"]["entity_type"] == "context.issue"
        assert row.payload["data"]["reference"] == issue.reference
        assert row.payload["data"]["label"] == str(issue)
        assert row.payload["id"] == str(row.pk)

    def test_a_webhook_receives_the_modules_and_the_events_it_chose(self):
        WebhookFactory(modules=["assets"])
        WebhookFactory(actions=[WebhookAction.DELETED])
        wanted = WebhookFactory(modules=["context"], actions=[WebhookAction.CREATED])

        IssueFactory()

        assert list(WebhookDelivery.objects.values_list("webhook_id", flat=True)) == [wanted.pk]

    def test_an_inactive_webhook_receives_nothing(self):
        WebhookFactory(is_active=False)

        IssueFactory()

        assert not WebhookDelivery.objects.exists()

    def test_several_saves_of_a_record_are_one_event(self):
        WebhookFactory(actions=[WebhookAction.UPDATED])
        issue = IssueFactory()

        issue.description = "First"
        issue.save()
        issue.description = "Second"
        issue.save()

        assert WebhookDelivery.objects.count() == 1

    def test_a_change_of_the_relations_is_an_update(self):
        WebhookFactory(actions=[WebhookAction.UPDATED])
        issue = IssueFactory()
        scope = ScopeFactory()

        issue.scopes.add(scope)

        row = WebhookDelivery.objects.get()
        assert (row.event, row.entity_id) == ("context.issue.updated", str(issue.pk))

    def test_a_change_made_from_the_other_side_updates_the_record_named(self):
        WebhookFactory(modules=["context"], actions=[WebhookAction.UPDATED])
        issue = IssueFactory()
        scope = ScopeFactory()
        WebhookDelivery.objects.all().delete()

        scope.issue_set.add(issue)

        assert set(WebhookDelivery.objects.values_list("entity_id", flat=True)) == {str(issue.pk)}

    def test_the_save_of_a_transition_is_the_transition(self):
        WebhookFactory(actions=[WebhookAction.UPDATED, WebhookAction.TRANSITIONED])
        owner = UserFactory()
        issue = IssueFactory()

        issue.transition_to("pending", user=owner, comment="Ready for review")

        row = WebhookDelivery.objects.get()
        assert row.event == "context.issue.transitioned"
        transition = row.payload["data"]["transition"]
        assert (transition["to"], transition["comment"]) == ("pending", "Ready for review")
        assert row.payload["data"]["actor"] == {"id": str(owner.pk), "name": owner.display_name}

    def test_a_change_rolled_back_takes_its_events_with_it(self):
        WebhookFactory()

        with pytest.raises(RuntimeError), transaction.atomic():
            IssueFactory()
            raise RuntimeError

        assert not WebhookDelivery.objects.exists()

    def test_a_deletion_is_sent_with_what_the_record_was(self):
        WebhookFactory(actions=[WebhookAction.DELETED])
        issue = IssueFactory()
        reference, label = issue.reference, str(issue)

        issue.delete()

        row = WebhookDelivery.objects.get()
        assert row.event == "context.issue.deleted"
        assert row.reach_checked
        assert (row.payload["data"]["reference"], row.payload["data"]["label"]) == (reference, label)
        assert "url" not in row.payload["data"]

    def test_the_catalogue_names_every_event(self):
        names = events.event_types()

        assert "context.issue.created" in names
        assert "compliance.action_plan.transitioned" in names
        assert not any(name.startswith("system.") for name in names)


@pytest.mark.usefixtures("enabled")
class TestReachOfTheOwner:
    def test_an_event_is_kept_for_an_owner_who_reaches_the_record(self):
        scope = ScopeFactory()
        WebhookFactory(owner=_member_of(scope))
        IssueFactory(scope=scope)

        assert delivery.settle_queued(_later()) == 1

        assert WebhookDelivery.objects.get().state == DeliveryState.PENDING

    def test_an_event_of_another_scope_is_dropped(self):
        mine, theirs = ScopeFactory(), ScopeFactory()
        WebhookFactory(owner=_member_of(mine))
        IssueFactory(scope=theirs)

        assert delivery.settle_queued(_later()) == 0

        assert not WebhookDelivery.objects.exists()

    def test_the_scopes_set_after_the_save_are_the_ones_read(self):
        """A form saves the record, then its scopes : the event waits for both."""
        mine, theirs = ScopeFactory(), ScopeFactory()
        WebhookFactory(owner=_member_of(mine))
        issue = Issue.objects.create(name="Filed afterwards")
        issue.scopes.set([theirs])

        delivery.settle_queued(_later())

        assert not WebhookDelivery.objects.exists()

    def test_an_event_waits_for_the_change_to_be_written(self):
        WebhookFactory()
        IssueFactory()

        assert delivery.settle_queued(timezone.now()) == 0

        assert WebhookDelivery.objects.get().state == DeliveryState.QUEUED

    def test_an_owner_without_the_read_permission_receives_nothing(self):
        scope = ScopeFactory()
        WebhookFactory(owner=_member_of(scope, "assets.essential_asset.read"))
        IssueFactory(scope=scope)

        delivery.settle_queued(_later())

        assert not WebhookDelivery.objects.exists()

    def test_a_deactivated_owner_receives_nothing(self):
        owner = UserFactory(is_superuser=True)
        WebhookFactory(owner=owner)
        IssueFactory()
        owner.is_active = False
        owner.save()

        delivery.settle_queued(_later())

        assert not WebhookDelivery.objects.exists()

    def test_the_deletion_of_a_record_of_another_scope_is_not_sent(self):
        mine, theirs = ScopeFactory(), ScopeFactory()
        WebhookFactory(owner=_member_of(mine))
        issue = IssueFactory(scope=theirs)

        issue.delete()

        assert not WebhookDelivery.objects.exists()

    def test_the_events_queued_before_a_deletion_are_kept_for_who_reached_it(self):
        scope = ScopeFactory()
        WebhookFactory(owner=_member_of(scope), actions=[WebhookAction.CREATED])
        issue = IssueFactory(scope=scope)

        issue.delete()
        delivery.settle_queued(_later())

        row = WebhookDelivery.objects.get()
        assert (row.event, row.state) == ("context.issue.created", DeliveryState.PENDING)
