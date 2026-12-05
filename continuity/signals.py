# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""RG-BCM-08 : the coverage of a plan changes while it is a draft.

A relation to many is written outside ``Model.save()``, so the guard listens
to ``m2m_changed`` : the web forms, the serializers, the MCP tools and the
admin all go through it. The dependencies of a BIA entry follow the same rule
(RG-BCM-04).
"""

from django.db.models.signals import m2m_changed
from django.dispatch import receiver
from django.utils.translation import gettext as _

from continuity.constants import BIA_DRAFT, PLAN_DRAFT
from continuity.models import BiaEntry, ContinuityPlan
from continuity.models.plan import COVERAGE_FIELDS
from core.lifecycle import LifecycleProtectedError

_WRITES = ("pre_add", "pre_remove", "pre_clear")


def _plan_guard(sender, instance, action, **kwargs):
    if action not in _WRITES or not isinstance(instance, ContinuityPlan) or instance._state.adding:
        return
    state = ContinuityPlan.objects.filter(pk=instance.pk).values_list("workflow_state", flat=True).first()
    if state is not None and state != PLAN_DRAFT:
        raise LifecycleProtectedError(_("The coverage of a plan is changed while it is a draft : revise it first."))


def _entry_guard(sender, instance, action, **kwargs):
    if action not in _WRITES or not isinstance(instance, BiaEntry):
        return
    instance._assert_draft()


for _field in COVERAGE_FIELDS:
    receiver(m2m_changed, sender=getattr(ContinuityPlan, _field).through, weak=False)(_plan_guard)

for _field in ("support_assets", "suppliers", "sites"):
    receiver(m2m_changed, sender=getattr(BiaEntry, _field).through, weak=False)(_entry_guard)
