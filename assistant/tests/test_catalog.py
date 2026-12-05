# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Guards on the curated tool allowlist."""

import re
import uuid

from django.test import override_settings

from assets.constants import (
    EssentialAssetStatus,
    SupplierStatus,
    SupportAssetStatus,
)
from assistant.catalog import (
    READ_ONLY_PREFIXES,
    TOOL_CATALOG,
    active_specs,
    catalog_signatures,
    plan_schema,
)
from compliance.constants import (
    ActionPlanStatus,
    AssessmentStatus,
    FrameworkStatus,
)
from context.constants import IndicatorStatus, IssueStatus, ObjectiveStatus

WRITE_VERBS = ("create", "update", "delete", "transition", "approve", "batch", "set_", "link", "unlink")

# Tools whose signature spells out a `status: a|b|c` enum, mapped to the model
# TextChoices the MCP `status` filter actually matches against. Drift here is
# what made "completed objectives" return nothing (the signature taught the
# planner a value the model never accepts), so it is pinned in CI.
STATUS_ENUM_TOOLS = {
    "list_objectives": ObjectiveStatus,
    "list_action_plans": ActionPlanStatus,
    "list_compliance_assessments": AssessmentStatus,
    "list_frameworks": FrameworkStatus,
    "list_indicators": IndicatorStatus,
    "list_issues": IssueStatus,
    "list_suppliers": SupplierStatus,
    "list_essential_assets": EssentialAssetStatus,
    "list_support_assets": SupportAssetStatus,
}


def test_every_catalog_tool_is_read_only():
    for name in TOOL_CATALOG:
        assert name.startswith(READ_ONLY_PREFIXES), name
        for verb in WRITE_VERBS:
            assert verb not in name, name


def test_every_catalog_tool_exists_in_mcp_registry():
    """Drift guard: a renamed or removed MCP tool must fail CI, not production."""
    from mcp.api.views_mcp import get_mcp_server

    server = get_mcp_server()
    for name in TOOL_CATALOG:
        assert server.get_tool(name) is not None, f"{name} missing from MCP registry"


def test_plan_schema_constrains_tool_names_and_step_count():
    schema = plan_schema(3)
    steps = schema["properties"]["steps"]
    assert steps["maxItems"] == 3
    assert steps["items"]["properties"]["tool"]["enum"] == sorted(s.name for s in active_specs())
    assert "steps" in schema["required"]


def test_signatures_fit_in_a_small_prompt():
    """The signature block goes verbatim into every routing prompt, so keep it terse.

    The guard is per-signature rather than only a total. A fixed total ceiling
    fails on the release that adds a module, whatever the quality of the tools
    it adds : this one sat at 4905 of 5000 with five modules, so module 6 broke
    it by existing. What the prompt budget actually cares about is that no
    single tool is verbose, which is what the comment always asked for, plus a
    generous absolute cap so unbounded growth still trips.
    """
    text = catalog_signatures()
    specs = active_specs()

    mean_length = len(text) / len(specs)
    assert mean_length < 180, (
        f"signatures average {mean_length:.0f} chars; keep each one to a "
        f"parameter list and one sentence. Spell an enum only where the planner "
        f"cannot guess the values."
    )
    longest = max(text.split("\n"), key=len)
    # 450 is above the longest signature the platform already ships
    # (list_suppliers, 411). Tightening it is a separate sweep, not this one.
    assert len(longest) < 450, (
        f"one signature is {len(longest)} chars: {longest[:90]}"
    )
    # The absolute cap is deliberately tight : it should force whoever adds a
    # module to re-state the prompt budget rather than drift past it. Restated
    # at 7500 for module 9 (training : the catalogue, the competencies and the
    # progress of a campaign, about 300 characters).
    # Raised to 8000 for module 10 (business continuity, four read tools at
    # about 140 chars each, well under the mean).
    assert len(text) < 8000
    assert text.count("\n") == len(specs) - 1


def test_documented_status_enums_match_model_choices():
    """Every status value advertised to the planner must be a real model choice.

    A bare or stale `status:` enum is exactly what made `list_objectives` filter
    on a value the model can never accept (so "completed objectives" returned
    nothing). Pin the documented values to the source-of-truth TextChoices.
    """
    for name, choices in STATUS_ENUM_TOOLS.items():
        signature = TOOL_CATALOG[name].signature
        match = re.search(r"status:\s*([a-z_|]+)", signature)
        assert match, f"{name} no longer documents its status enum"
        documented = match.group(1).split("|")
        valid = set(choices.values)
        assert set(documented) <= valid, (
            f"{name} documents status values not in {choices.__name__}: "
            f"{sorted(set(documented) - valid)}"
        )


def test_semantic_tool_gated_by_setting():
    with override_settings(AI_ASSISTANT_SEMANTIC_ENABLED=False):
        assert "semantic_search_requirements" not in {s.name for s in active_specs()}
        enum = plan_schema(3)["properties"]["steps"]["items"]["properties"]["tool"]["enum"]
        assert "semantic_search_requirements" not in enum
    with override_settings(AI_ASSISTANT_SEMANTIC_ENABLED=True):
        assert "semantic_search_requirements" in {s.name for s in active_specs()}
    # Always present in the full catalog so the engine can execute it.
    assert "semantic_search_requirements" in TOOL_CATALOG


def test_detail_routes_reverse():
    pk = str(uuid.uuid4())
    for spec in TOOL_CATALOG.values():
        if not spec.detail_route:
            continue
        record = {"id": pk, spec.url_pk_field: pk}
        assert spec.record_url(record), spec.name


def test_build_card_uses_title_fields_and_subtitle():
    spec = TOOL_CATALOG["list_management_review_decisions"]
    record = {
        "id": str(uuid.uuid4()),
        "reference": "DECS-1",
        "title": "Renew SOC contract",
        "status": "in_progress",
    }
    card = spec.build_card(record)
    assert card["title"] == "DECS-1 Renew SOC contract"
    assert card["subtitle"] == "in progress"
    assert card["url"]
    assert card["icon"] == spec.icon
