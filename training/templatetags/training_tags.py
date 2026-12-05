# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Template tags of module 9 (training)."""

from django import template

register = template.Library()


def pending_enrolments(user):
    """The enrolments ``user`` still has to complete : pending, in a running
    campaign. Scope-independent on purpose : a user always sees their own
    rows (RG-TRN-16)."""
    from training.constants import CAMPAIGN_RUNNING, EnrolmentStatus
    from training.models import TrainingEnrolment

    return TrainingEnrolment.objects.filter(
        user=user, status=EnrolmentStatus.PENDING, campaign__workflow_state=CAMPAIGN_RUNNING,
    )


@register.simple_tag(takes_context=True)
def pending_training_count(context):
    """``{% pending_training_count as n %}`` : the badge of the user menu."""
    request = context.get("request")
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return 0
    return pending_enrolments(user).count()
