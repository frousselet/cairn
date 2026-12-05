# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The four lifecycles of module 10 (business continuity), generated from the
tables in ``continuity/constants.py`` (single source of truth). Imported from
``ContinuityConfig.ready()``; omitting the import fails silently, so the tests
assert each model resolves the lifecycle it declares."""

from continuity.constants import (
    ACTIVATION_STATES,
    ACTIVATION_TRANSITIONS,
    BIA_STATES,
    BIA_TRANSITIONS,
    EXERCISE_STATES,
    EXERCISE_TRANSITIONS,
    PLAN_STATES,
    PLAN_TRANSITIONS,
)
from core.lifecycle import lifecycle_from_state_flags, register_lifecycle

BIA_LIFECYCLE_NAME = "business_impact_analysis"
PLAN_LIFECYCLE_NAME = "continuity_plan"
EXERCISE_LIFECYCLE_NAME = "continuity_exercise"
ACTIVATION_LIFECYCLE_NAME = "plan_activation"


def _register(name, states, transitions):
    return register_lifecycle(lifecycle_from_state_flags(name, states, transitions, layout="graph"))


BIA_LIFECYCLE = _register(BIA_LIFECYCLE_NAME, BIA_STATES, BIA_TRANSITIONS)
PLAN_LIFECYCLE = _register(PLAN_LIFECYCLE_NAME, PLAN_STATES, PLAN_TRANSITIONS)
EXERCISE_LIFECYCLE = _register(EXERCISE_LIFECYCLE_NAME, EXERCISE_STATES, EXERCISE_TRANSITIONS)
ACTIVATION_LIFECYCLE = _register(ACTIVATION_LIFECYCLE_NAME, ACTIVATION_STATES, ACTIVATION_TRANSITIONS)
