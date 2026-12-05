# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Services of module 10 shared by the web, REST and MCP surfaces.

An activation is declared, logged and stood down here only (RG-BCM-16 to
RG-BCM-19), so every surface applies the same rules and appends the same
automatic log entries. Permissions are checked by the calling surface;
the lifecycle transition runs inside, so the move is recorded.
"""

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from continuity.constants import (
    ACTIVATION_ACTIVE,
    ACTIVATION_STOOD_DOWN,
    PLAN_ACTIVE,
    LogEntryKind,
)
from core.lifecycle import DomainRefusalError


def activate_plan(plan, user, reason, incident=None):
    """RG-BCM-16 : declare an activation of an active plan, at most one active
    activation per plan. Returns the activation, in ``active``; the
    transition appends the first log line and notifies (RG-BCM-19)."""
    from continuity.models import ContinuityPlan, PlanActivation

    reason = (reason or "").strip()
    if not reason:
        raise DomainRefusalError(_("Say why the plan is activated."))
    with transaction.atomic():
        plan = ContinuityPlan.objects.select_for_update().get(pk=plan.pk)
        if plan.workflow_state != PLAN_ACTIVE:
            raise DomainRefusalError(_("Only an active plan can be activated."))
        if plan.activations.filter(workflow_state=ACTIVATION_ACTIVE).exists():
            raise DomainRefusalError(_("This plan is already activated : stand the current activation down first."))
        activation = PlanActivation.objects.create(
            plan=plan, incident=incident, reason=reason,
            activated_at=timezone.now(), activated_by=user, created_by=user,
        )
        try:
            with transaction.atomic():
                activation.transition_to(ACTIVATION_ACTIVE, user, comment=reason, enforce_permission=False)
        except IntegrityError as exc:
            raise DomainRefusalError(
                _("This plan is already activated : stand the current activation down first.")
            ) from exc
    return activation


def add_log_entry(activation, user, text, step=None):
    """RG-BCM-17 : append a line to the log of an active activation. A step
    given marks it reached (once)."""
    from continuity.models import ActivationLogEntry

    text = (text or "").strip()
    if activation.workflow_state != ACTIVATION_ACTIVE:
        raise DomainRefusalError(_("The log of an activation is written while it is active."))
    kind = LogEntryKind.NOTE
    if step is not None:
        if step.plan_id != activation.plan_id:
            raise DomainRefusalError(_("This step belongs to another plan."))
        if activation.log_entries.filter(kind=LogEntryKind.STEP_REACHED, step=step).exists():
            raise DomainRefusalError(_("This step is already marked as reached."))
        kind = LogEntryKind.STEP_REACHED
        if not text:
            text = _("Step reached : %(step)s") % {"step": step.title}
    if not text:
        raise DomainRefusalError(_("Write the entry."))
    return ActivationLogEntry.objects.create(activation=activation, author=user, text=text, step=step, kind=kind)


def stand_down(activation, user, comment):
    """RG-BCM-18 : end an activation; the transition stamps who, when and the
    achieved recovery time."""
    comment = (comment or "").strip()
    if not comment:
        raise DomainRefusalError(_("Say why the activation is stood down."))
    if activation.workflow_state != ACTIVATION_ACTIVE:
        raise DomainRefusalError(_("Only an active activation can be stood down."))
    activation.transition_to(ACTIVATION_STOOD_DOWN, user, comment=comment, enforce_permission=False)
    return activation
