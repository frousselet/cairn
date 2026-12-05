# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Read helper behind the *Continuity* reverse card (README §8, RG-BCM-22).

An essential asset, an activity, a support asset, a site and an incident each
show the continuity records about them, through the shared
``continuity/includes/continuity_card.html``, filtered by the reader's scopes
and shown only to a reader of the module.
"""

from continuity.constants import ACTIVATION_ACTIVE, BIA_VALIDATED
from core.scoping import scoped_queryset


def continuity_card_context(user, *, activity=None, essential_asset=None, support_asset=None, site=None,
                            incident=None):
    """What the *Continuity* card of another register's page shows, or
    ``None`` when the reader may read no continuity record."""
    can_plans = user.is_superuser or user.has_perm("continuity.plan.read")
    can_bia = user.is_superuser or user.has_perm("continuity.bia.read")
    can_activations = user.is_superuser or user.has_perm("continuity.activation.read")
    if not (can_plans or can_bia or can_activations):
        return None
    ctx = {"plans": [], "entry": None, "activations": [], "can_activate": False}
    if can_bia and (activity is not None or essential_asset is not None):
        from continuity.models import BiaEntry

        entries = BiaEntry.objects.filter(analysis__workflow_state=BIA_VALIDATED)
        entries = entries.filter(activity=activity) if activity is not None else entries.filter(
            essential_asset=essential_asset,
        )
        ctx["entry"] = scoped_queryset(user, entries.select_related("analysis")).order_by(
            "-analysis__validated_at",
        ).first()
    if can_plans:
        from continuity.models import ContinuityPlan

        plans = ContinuityPlan.objects.none()
        if activity is not None:
            plans = activity.continuity_plans.all()
        elif essential_asset is not None:
            plans = essential_asset.continuity_plans.all()
        elif support_asset is not None:
            plans = support_asset.continuity_plans.all()
        elif site is not None:
            plans = site.continuity_plans.all()
        ctx["plans"] = list(scoped_queryset(user, plans).select_related("owner").order_by("reference"))
    if can_activations:
        from continuity.models import PlanActivation

        activations = PlanActivation.objects.none()
        if incident is not None:
            activations = incident.plan_activations.all()
        elif ctx["plans"]:
            activations = PlanActivation.objects.filter(
                plan__in=[p.pk for p in ctx["plans"]], workflow_state=ACTIVATION_ACTIVE,
            )
        ctx["activations"] = list(scoped_queryset(user, activations).select_related("plan").order_by("-activated_at"))
    ctx["can_activate"] = bool(incident is not None and (
        user.is_superuser or user.has_perm("continuity.activation.create")
    ))
    ctx["incident"] = incident
    ctx["show"] = bool(ctx["plans"] or ctx["entry"] or ctx["activations"] or ctx["can_activate"])
    return ctx



def continuity_dashboard_context(user, today):
    """Context of the *Continuity* dashboard widget (README §8) : the active
    activations first, then the active plans whose recovery time exceeds a
    covered RTO (RG-BCM-10) and those whose exercise is overdue (RG-BCM-13).
    Each block is gated on its read permission and filtered by the scopes."""
    from continuity.constants import ACTIVATION_ACTIVE
    from continuity.models import ContinuityPlan, PlanActivation
    from core.lifecycle import reportable

    ctx = {
        "continuity_active_activations": [],
        "continuity_rto_not_met": [],
        "continuity_exercise_overdue": [],
        "continuity_active_plan_count": 0,
    }
    if user.is_superuser or user.has_perm("continuity.activation.read"):
        ctx["continuity_active_activations"] = list(scoped_queryset(
            user, PlanActivation.objects.filter(workflow_state=ACTIVATION_ACTIVE).select_related("plan", "incident"),
        ).order_by("activated_at"))
    if user.is_superuser or user.has_perm("continuity.plan.read"):
        plans = list(scoped_queryset(user, reportable(ContinuityPlan.objects.all())).select_related("owner")
                     .order_by("reference"))
        ctx["continuity_active_plan_count"] = len(plans)
        ctx["continuity_rto_not_met"] = [plan for plan in plans if plan.rto_not_met]
        ctx["continuity_exercise_overdue"] = [
            {"plan": plan, "days_late": (today - plan.next_exercise_due).days}
            for plan in plans if plan.next_exercise_due and plan.next_exercise_due < today
        ]
    return ctx
