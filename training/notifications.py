# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Notifications of module 9 (README §7).

Same contract as ``documents.notifications`` : one in-app row per recipient,
rendered in the recipient's language, created in the surrounding transaction,
email + WebSocket delivery scheduled on commit. No new notification model.
"""

from django.urls import reverse
from django.utils.translation import gettext as _

from accounts.constants import NotificationType
from documents.notifications import _send


def notify_training_requested(campaign, users, actor=None):
    course = campaign.course
    url = reverse("training:my-trainings")

    def render():
        return (
            _("Training to complete : %(title)s") % {"title": course.title},
            _("Please complete %(title)s before %(due)s.") % {
                "title": course.title, "due": campaign.due_date.isoformat(),
            },
        )

    return _send(users, NotificationType.TRAINING_REQUESTED, campaign, url, render, actor=actor)


def notify_training_reminder(enrolment):
    campaign = enrolment.campaign
    course = campaign.course
    url = reverse("training:my-trainings")

    def render():
        return (
            _("Reminder : %(title)s to complete") % {"title": course.title},
            _("%(title)s is waiting for you (due %(due)s).") % {
                "title": course.title, "due": campaign.due_date.isoformat(),
            },
        )

    return _send([enrolment.user], NotificationType.TRAINING_REMINDER, campaign, url, render)


def notify_competency_expiring(competency, user, cell, campaigns=()):
    """RG-TRN-19 : the person, and the owner of the competency in copy, with
    the running campaigns of a satisfying course, if any."""
    url = reverse("training:my-trainings")
    names = ", ".join(c.name for c in campaigns)

    def render():
        message = _("Your competency %(name)s is valid until %(until)s.") % {
            "name": competency.name, "until": cell.valid_until.isoformat(),
        }
        if names:
            message += " " + _("Running campaigns that renew it : %(names)s.") % {"names": names}
        return _("Competency expiring : %(name)s") % {"name": competency.name}, message

    recipients = [user] + ([competency.owner] if competency.owner else [])
    return _send(recipients, NotificationType.COMPETENCY_EXPIRING, competency, url, render)


def competency_expiring_sent(competency, user, since):
    """RG-TRN-19 : once per completion. Whether ``user`` was already told that
    ``competency`` expires on or after ``since``, the date of the completion
    that holds it : a new completion starts a new cycle."""
    from django.contrib.contenttypes.models import ContentType

    from accounts.models import Notification

    return Notification.objects.filter(
        recipient=user,
        notification_type=NotificationType.COMPETENCY_EXPIRING,
        target_content_type=ContentType.objects.get_for_model(type(competency)),
        target_object_id=str(competency.pk),
        created_at__date__gte=since,
    ).exists()
