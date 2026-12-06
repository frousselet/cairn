# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from accounts.api.permissions import ModulePermission

COMPLIANCE_ACTION_MAP = {
    "validate": "validate",
    "assess": "assess",
    "archive": "update",
    "summary": "read",
    "tree": "read",
    "reorder": "update",
    "overdue": "read",
    "dashboard": "read",
    "matrix": "read",
    "coverage": "read",
    "compliance_summary": "read",
    "overall_trend": "read",
}


class CompliancePermission(ModulePermission):
    """RBAC permission check for the compliance module."""

    custom_action_map = COMPLIANCE_ACTION_MAP
