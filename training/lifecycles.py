# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The three lifecycles of module 9 (training), generated from the tables in
``training/constants.py`` (single source of truth). Imported from
``TrainingConfig.ready()``; omitting the import fails silently, so the tests
assert each model resolves the lifecycle it declares."""

from core.lifecycle import lifecycle_from_state_flags, register_lifecycle
from training.constants import (
    CAMPAIGN_STATES,
    CAMPAIGN_TRANSITIONS,
    COMPETENCY_STATES,
    COMPETENCY_TRANSITIONS,
    COURSE_STATES,
    COURSE_TRANSITIONS,
)

COURSE_LIFECYCLE_NAME = "training_course"
COMPETENCY_LIFECYCLE_NAME = "competency"
CAMPAIGN_LIFECYCLE_NAME = "training_campaign"


def _register(name, states, transitions):
    return register_lifecycle(lifecycle_from_state_flags(name, states, transitions, layout="graph"))


COURSE_LIFECYCLE = _register(COURSE_LIFECYCLE_NAME, COURSE_STATES, COURSE_TRANSITIONS)
COMPETENCY_LIFECYCLE = _register(COMPETENCY_LIFECYCLE_NAME, COMPETENCY_STATES, COMPETENCY_TRANSITIONS)
CAMPAIGN_LIFECYCLE = _register(CAMPAIGN_LIFECYCLE_NAME, CAMPAIGN_STATES, CAMPAIGN_TRANSITIONS)
