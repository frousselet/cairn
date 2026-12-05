# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Notifications of module 10 (README §7).

Same contract as ``documents.notifications`` : one in-app row per recipient,
rendered in the recipient's language, created in the surrounding transaction,
delivered on commit.
"""

from django.urls import reverse
from django.utils.translation import gettext as _

from accounts.constants import NotificationType
from documents.notifications import _send


def notify_plan_activated(activation, actor=None):
    """RG-BCM-19 : the plan owner and the people assigned to the roles that
    own its steps."""
    plan = activation.plan
    recipients = [plan.owner] if plan.owner_id else []
    for step in plan.steps.select_related("owner_role").prefetch_related("owner_role__assigned_users"):
        recipients.extend(step.owner_role.assigned_users.all())
    url = reverse("continuity:activation-detail", kwargs={"pk": activation.pk})

    def render():
        return (
            _("Continuity plan activated : %(plan)s") % {"plan": plan.name},
            _("%(ref)s : %(reason)s") % {"ref": activation.reference, "reason": activation.reason},
        )

    return _send(recipients, NotificationType.PLAN_ACTIVATED, activation, url, render, actor=actor)


def notify_exercise_due(plan, overdue):
    recipients = [plan.owner] if plan.owner_id else []
    url = reverse("continuity:plan-detail", kwargs={"pk": plan.pk})
    kind = NotificationType.EXERCISE_OVERDUE if overdue else NotificationType.EXERCISE_DUE

    def render():
        values = {"plan": plan.name, "date": plan.next_exercise_due.isoformat()}
        if overdue:
            return (
                _("Continuity exercise overdue : %(plan)s") % values,
                _("%(plan)s was due to be exercised on %(date)s.") % values,
            )
        return (
            _("Continuity exercise due : %(plan)s") % values,
            _("%(plan)s is due to be exercised on %(date)s.") % values,
        )

    return _send(recipients, kind, plan, url, render)


def notify_bia_review_due(analysis):
    recipients = [analysis.owner] if analysis.owner_id else []
    url = reverse("continuity:analysis-detail", kwargs={"pk": analysis.pk})

    def render():
        values = {"name": analysis.name, "date": analysis.next_review_date.isoformat()}
        return (
            _("Business impact analysis to review : %(name)s") % values,
            _("%(name)s was due for review on %(date)s.") % values,
        )

    return _send(recipients, NotificationType.BIA_REVIEW_DUE, analysis, url, render)
