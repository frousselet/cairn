# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy


class UserType(models.TextChoices):
    HUMAN = "human", _("Human")
    ROBOT = "robot", _("Robot")


class ThemePreference(models.TextChoices):
    SYSTEM = "system", _("System")
    LIGHT = "light", _("Light")
    DARK = "dark", _("Dark")


class PermissionAction(models.TextChoices):
    CREATE = "create", _("Create")
    READ = "read", _("Read")
    UPDATE = "update", _("Update")
    DELETE = "delete", _("Delete")
    ACCESS = "access", _("Access")
    APPROVE = "approve", _("Approve")


class AccessEventType(models.TextChoices):
    LOGIN_SUCCESS = "login_success", _("Successful login")
    LOGIN_FAILED = "login_failed", _("Failed login")
    LOGOUT = "logout", _("Logout")
    TOKEN_REFRESH = "token_refresh", _("Token refresh")
    PASSWORD_CHANGE = "password_change", _("Password change")
    ACCOUNT_LOCKED = "account_locked", _("Account locked")
    ACCOUNT_UNLOCKED = "account_unlocked", _("Account unlocked")
    PASSKEY_LOGIN_SUCCESS = "passkey_login_success", _("Passkey login")
    PASSKEY_LOGIN_FAILED = "passkey_login_failed", _("Passkey login failed")
    PASSKEY_REGISTERED = "passkey_registered", _("Passkey registered")
    PASSKEY_DELETED = "passkey_deleted", _("Passkey deleted")
    IMPERSONATION_START = "impersonation_start", _("Impersonation started")
    IMPERSONATION_STOP = "impersonation_stop", _("Impersonation stopped")
    USER_INVITED = "user_invited", _("User invited")
    ACCOUNT_ACTIVATED = "account_activated", _("Account activated")
    SSO_LOGIN_FAILED = "sso_login_failed", _("Single sign-on refused")
    SSO_ACCOUNT_CREATED = "sso_account_created", _("Account created at single sign-on")


class FailureReason(models.TextChoices):
    INVALID_PASSWORD = "invalid_password", _("Invalid password")
    ACCOUNT_LOCKED = "account_locked", _("Account locked")
    ACCOUNT_INACTIVE = "account_inactive", _("Inactive account")
    USER_NOT_FOUND = "user_not_found", _("User not found")


class NotificationType(models.TextChoices):
    LIFECYCLE_SUBMITTED = "lifecycle_submitted", _("Element pending validation")
    TRUST_DOCUMENT_REQUESTED = "trust_document_requested", _("Trust Center document request")
    POLICY_REVIEW_DUE = "policy_review_due", _("Document review due")
    POLICY_REVIEW_OVERDUE = "policy_review_overdue", _("Document review overdue")
    POLICY_VERSION_IN_FORCE = "policy_version_in_force", _("New document version in force")
    ACKNOWLEDGEMENT_REQUESTED = "acknowledgement_requested", _("Document to acknowledge")
    ACKNOWLEDGEMENT_REMINDER = "acknowledgement_reminder", _("Acknowledgement reminder")
    CONTROL_TEST_DUE = "control_test_due", _("Control test due")
    CONTROL_TEST_OVERDUE = "control_test_overdue", _("Control test overdue")
    CONTROL_TEST_FAILED = "control_test_failed", _("Control test failed")
    TRAINING_REQUESTED = "training_requested", _("Training to complete")
    TRAINING_REMINDER = "training_reminder", _("Training reminder")
    COMPETENCY_EXPIRING = "competency_expiring", _("Competency expiring")
    PLAN_ACTIVATED = "plan_activated", _("Continuity plan activated")
    EXERCISE_DUE = "continuity_exercise_due", _("Continuity exercise due")
    EXERCISE_OVERDUE = "continuity_exercise_overdue", _("Continuity exercise overdue")
    BIA_REVIEW_DUE = "bia_review_due", _("Business impact analysis review due")


# Lockout settings
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15

# Permission registry: module -> feature -> list of actions
# Each entry generates Permission objects in the data migration.
PERMISSION_REGISTRY = {
    "context": {
        "scope": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Scopes"),
        },
        "issue": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Issues"),
        },
        "stakeholder": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Stakeholders"),
        },
        "expectation": {
            "actions": ["create", "read", "update", "delete"],
            "label": _("Expectations"),
        },
        "objective": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Objectives"),
        },
        "swot": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("SWOT analyses"),
        },
        "role": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Roles"),
        },
        "role_assign": {
            "actions": ["update"],
            "label": _("Role assignment"),
        },
        "activity": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Activities"),
        },
        "indicator": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Indicators"),
        },
        "stakeholder_feedback": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Stakeholder feedback"),
        },
        "site": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Sites"),
        },
        "config": {
            "actions": ["read", "update"],
            "label": _("Context configuration"),
        },
        "export": {
            "actions": ["read"],
            "label": _("Context export"),
        },
        "audit_trail": {
            "actions": ["read"],
            "label": _("Context audit trail"),
        },
    },
    "assets": {
        "essential_asset": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Essential assets"),
        },
        "essential_asset_evaluate": {
            "actions": ["update"],
            "label": _("Essential asset evaluation"),
        },
        "support_asset": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Support assets"),
        },
        "dependency": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Dependencies"),
        },
        "group": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Asset groups"),
        },
        "supplier": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Suppliers"),
        },
        "supplier_dependency": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Supplier dependencies"),
        },
        "contract": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Contracts"),
        },
        "certificate": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Certificates"),
        },
        "import": {
            "actions": ["create"],
            "label": _("Asset import"),
        },
        "config": {
            "actions": ["create", "read", "update", "delete"],
            "label": _("Asset configuration"),
        },
        "export": {
            "actions": ["read"],
            "label": _("Asset export"),
        },
        "audit_trail": {
            "actions": ["read"],
            "label": _("Asset audit trail"),
        },
    },
    "compliance": {
        "framework": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Frameworks"),
        },
        "section": {
            "actions": ["create", "read", "update", "delete"],
            "label": _("Sections"),
        },
        "requirement": {
            "actions": ["create", "read", "update", "delete", "approve", "assess"],
            "label": _("Requirements"),
        },
        "assessment": {
            "actions": ["create", "read", "update", "delete", "approve", "validate"],
            "label": _("Compliance assessments"),
        },
        "finding": {
            "actions": ["create", "read", "update", "delete", "validate"],
            "label": _("Nonconformities"),
        },
        "mapping": {
            "actions": ["create", "read", "update", "delete"],
            "label": _("Inter-framework mappings"),
        },
        "action_plan": {
            "actions": ["create", "read", "update", "delete", "approve", "validate", "implement", "close", "cancel"],
            "label": _("Action plans"),
        },
        "config": {
            "actions": ["read", "update"],
            "label": _("Compliance configuration"),
        },
        "export": {
            "actions": ["read"],
            "label": _("Compliance export"),
        },
        "audit_trail": {
            "actions": ["read"],
            "label": _("Compliance audit trail"),
        },
    },
    "risks": {
        "assessment": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Risk assessments"),
        },
        "criteria": {
            "actions": ["create", "read", "update", "delete"],
            "label": _("Risk criteria"),
        },
        "risk": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Risk register"),
        },
        "treatment": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Treatment plans"),
        },
        "acceptance": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Risk acceptances"),
        },
        "threat": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Threats"),
        },
        "vulnerability": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Vulnerabilities"),
        },
        "iso27005": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("ISO 27005 analyses"),
        },
        "ebios_assessment": {
            "actions": ["read", "update", "validate"],
            "label": _("EBIOS RM assessment pilotage"),
        },
        "ebios_baseline": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("EBIOS RM security baseline (workshop 1)"),
        },
        "ebios_risk_source": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("EBIOS RM risk sources and objectives (workshop 2)"),
        },
        "ebios_ecosystem": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("EBIOS RM ecosystem stakeholders (workshop 3)"),
        },
        "ebios_strategic": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("EBIOS RM strategic scenarios (workshop 3)"),
        },
        "ebios_operational": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("EBIOS RM operational scenarios (workshop 4)"),
        },
        "ebios_summary": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("EBIOS RM summary and PACS (workshop 5)"),
        },
        "export": {
            "actions": ["read"],
            "label": _("Risk export"),
        },
        "audit_trail": {
            "actions": ["read"],
            "label": _("Risk audit trail"),
        },
    },
    "incidents": {
        "incident": {
            "actions": ["create", "read", "update", "delete", "validate"],
            "label": _("Security incidents"),
        },
        "event": {
            "actions": ["create", "read", "update", "delete", "validate"],
            "label": _("Security events"),
        },
        "response_plan": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Incident response plans"),
        },
        "evidence": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Incident evidence"),
        },
        "notification": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Incident notifications"),
        },
        "review": {
            "actions": ["create", "read", "update", "delete", "validate"],
            "label": _("Post-incident reviews"),
        },
    },
    "documents": {
        "policy": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Documents"),
        },
        "acknowledgement": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Acknowledgement campaigns"),
        },
    },
    "training": {
        "course": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Training courses"),
        },
        "competency": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Competencies"),
        },
        "campaign": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Training campaigns"),
        },
    },
    "controls": {
        "control": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": pgettext_lazy("control", "Controls"),
        },
        "test": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Control tests"),
        },
    },
    "continuity": {
        "bia": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Business impact analyses"),
        },
        "plan": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Continuity plans"),
        },
        "exercise": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Continuity exercises"),
        },
        "activation": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Plan activations"),
        },
    },
    "reports": {
        "report": {
            "actions": ["create", "read", "delete"],
            "label": _("Reports"),
        },
        "management_review": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Management reviews"),
        },
    },
    "trust_center": {
        "settings": {
            "actions": ["read", "update"],
            "label": pgettext_lazy("trust center", "Settings"),
        },
        "certification": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Certifications"),
        },
        "subprocessor": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Subprocessors"),
        },
        "measure": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Measures"),
        },
        "document": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": pgettext_lazy("trust center", "Documents"),
        },
        "document_request": {
            "actions": ["read", "approve", "delete"],
            "label": _("Document requests"),
        },
    },
    "system": {
        "admin_django": {
            "actions": ["access"],
            "label": _("Django administration"),
        },
        "users": {
            "actions": ["create", "read", "update", "delete", "impersonate"],
            "label": _("Users"),
        },
        "groups": {
            "actions": ["create", "read", "update", "delete"],
            "label": _("Groups"),
        },
        "audit_trail": {
            "actions": ["read"],
            "label": _("System audit trail"),
        },
        "assistant_feedback": {
            "actions": ["read"],
            "label": _("AI assistant feedback"),
        },
        "data_import": {
            "actions": ["override_dates"],
            "label": _("Bulk data import"),
        },
        "config": {
            "actions": ["read", "update"],
            "label": _("System configuration"),
        },
        "webhooks": {
            "actions": ["create", "read", "update", "delete"],
            "label": _("Webhooks"),
        },
        "notifications": {
            "actions": ["read", "update"],
            "label": _("Notifications"),
        },
        "mcp": {
            "actions": ["access"],
            "label": _("MCP server"),
        },
        "oauth": {
            "actions": ["create", "read", "delete"],
            "label": _("OAuth credentials"),
        },
        "mcp_skill": {
            "actions": ["create", "read", "update", "delete", "approve"],
            "label": _("Agent skills"),
        },
    },
}

# Action labels for display
ACTION_LABELS = {
    "create": _("Create"),
    "read": _("Read"),
    "update": _("Update"),
    "delete": _("Delete"),
    "access": _("Access"),
    "override_dates": _("Override creation/modification dates"),
    "approve": _("Approve"),
    "assess": _("Assess"),
    "validate": _("Validate"),
    "implement": pgettext_lazy("permission", "Implement"),
    "close": pgettext_lazy("permission", "Close"),
    "cancel": pgettext_lazy("permission", "Cancel"),
    "impersonate": _("Impersonate"),
}

# Convenience: EBIOS RM feature names share the `ebios_` prefix so the UI can
# group them in dedicated sections under the Risks module.
EBIOS_FEATURE_PREFIX = "ebios_"

# Module labels for display
MODULE_LABELS = {
    "context": _("Governance"),
    "assets": _("Assets"),
    "risks": _("Risk management"),
    "compliance": _("Compliance"),
    "incidents": _("Incidents"),
    "documents": _("Documents"),
    "training": _("Training"),
    "controls": pgettext_lazy("control", "Controls"),
    "continuity": _("Business continuity"),
    "reports": _("Reports"),
    "trust_center": _("Trust Center"),
    "system": _("System"),
}


def _build_permission_name(module, feature, action):
    """Build a human-readable permission name."""
    module_label = MODULE_LABELS.get(module, module)
    feature_info = PERMISSION_REGISTRY.get(module, {}).get(feature, {})
    feature_label = feature_info.get("label", feature)
    action_label = ACTION_LABELS.get(action, action)
    return f"{module_label} - {feature_label} - {action_label}"


def get_all_permissions():
    """Yield (codename, name, module, feature, action) for every registered permission."""
    for module, features in PERMISSION_REGISTRY.items():
        for feature, info in features.items():
            for action in info["actions"]:
                codename = f"{module}.{feature}.{action}"
                name = _build_permission_name(module, feature, action)
                yield codename, name, module, feature, action


# System groups definition: name -> description + permission filter function
SYSTEM_GROUPS = {
    "Super Administrateur": {
        "description": _("Full technical administration of the platform. All permissions."),
        "filter": lambda codename: True,  # all permissions
    },
    "Administrateur": {
        "description": _("Full functional administration. All permissions except Django admin access."),
        "filter": lambda codename: codename != "system.admin_django.access",
    },
    "RSSI / DPO": {
        "description": _("GRC system steering. Read, create, update, approve. No deletion or system configuration."),
        "filter": lambda codename: (
            codename.endswith(".read")
            or codename.endswith(".create")
            or codename.endswith(".update")
            or codename.endswith(".approve")
            or codename.endswith(".access")
            or codename.endswith(".validate")
            or codename.endswith(".close")
            or codename.endswith(".cancel")
        )
        and codename != "system.admin_django.access"
        and codename != "system.config.update",
    },
    "Auditeur": {
        "description": _("Platform consultation and audit. Read-only access to all modules."),
        "filter": lambda codename: codename.endswith(".read"),
    },
    "Contributeur": {
        "description": _("GRC content contribution. Read, create, update. No deletion or system access."),
        "filter": lambda codename: (
            codename.endswith(".read")
            or codename.endswith(".create")
            or codename.endswith(".update")
            or codename.endswith(".implement")
        )
        and not codename.startswith("system."),
    },
    "Lecteur": {
        "description": _("Read-only access. Read on all modules except system."),
        "filter": lambda codename: codename.endswith(".read")
        and not codename.startswith("system."),
    },
}
