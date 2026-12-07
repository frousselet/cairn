# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Shared UI template tags for Cairn.

This module provides the canonical, reusable presentation primitives used
across the whole product. Templates SHOULD NOT reinvent these patterns
inline. New patterns belong here.

Loaded with: ``{% load ui %}``.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Iterable

from django import template
from django.urls import NoReverseMatch, reverse
from django.utils.safestring import mark_safe
from django.utils.translation import gettext, gettext_lazy as _, pgettext_lazy
from django.views.generic.detail import BaseDetailView

from core.navigation import NAV_TREE, nav_views

register = template.Library()


@register.simple_tag
def static_v(path):
    """Like ``{% static %}`` but appends the file's mtime as a ``?v=`` cache-buster.

    The project does not hash static filenames, so an edited JS / CSS asset would
    otherwise stay cached in the browser. Appending the modification time makes
    every change take effect on the next load. Falls back to the plain static URL
    if the file cannot be located.
    """
    import os

    from django.contrib.staticfiles import finders
    from django.templatetags.static import static as static_url

    url = static_url(path)
    try:
        found = finders.find(path)
        if found:
            url += ("&" if "?" in url else "?") + "v=" + str(int(os.path.getmtime(found)))
    except Exception:
        pass
    return url


# ───────────────────────── Module accents ──────────────────────────────────
#
# Editorial signal for each business module. Used by {% page_header %}
# to render a 4 px left accent bar plus a subtle tinted band so users
# get an immediate "where am I" cue on top of the calm neutral canvas.
#
# The values are validated identifiers; the actual colours live in CSS
# variables (--module-accent-* / --module-accent-*-soft) defined in
# static/css/cairn/00-tokens.css so light + dark mode can each tune the hue.

MODULE_ACCENTS = {
    "risks", "compliance", "assets", "context",
    "incidents", "documents", "training", "controls", "continuity", "reports", "accounts", "helpers", "dashboard",
    "trust-center",
}


# ───────────────────────── Illustrations ───────────────────────────────────
#
# Editorial line-art SVGs for empty states. The style is deliberate:
# stroke-only (no fill), 1.5 px stroke weight, currentColor for the
# base lines + var(--accent) for the one element that carries meaning.
# Recognisable but abstract: shields, folders, scrolls, seals, networks,
# calendars, buildings, magnifiers. They speak audit-grade tooling, not
# consumer mascots, and they inherit text colour so they work in both
# light and dark mode without overrides.

ILLUSTRATIONS = {
    "shield": """
        <svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.5"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
            <path d="M50 12 L78 22 V46 C78 64 66 78 50 86 C34 78 22 64 22 46 V22 Z"
                  opacity=".25" fill="currentColor" stroke="none"/>
            <path d="M50 12 L78 22 V46 C78 64 66 78 50 86 C34 78 22 64 22 46 V22 Z"/>
            <path d="M40 50 L48 58 L62 42" stroke="var(--accent)" stroke-width="2"/>
        </svg>
    """,
    "folder-check": """
        <svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.5"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
            <path d="M14 30 H38 L46 38 H86 V80 H14 Z"
                  opacity=".25" fill="currentColor" stroke="none"/>
            <path d="M14 30 H38 L46 38 H86 V80 H14 Z"/>
            <path d="M40 58 L48 66 L62 50" stroke="var(--accent)" stroke-width="2"/>
        </svg>
    """,
    "scroll": """
        <svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.5"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
            <rect x="22" y="18" width="56" height="68" rx="4"
                  opacity=".25" fill="currentColor" stroke="none"/>
            <rect x="22" y="18" width="56" height="68" rx="4"/>
            <line x1="32" y1="34" x2="68" y2="34"/>
            <line x1="32" y1="46" x2="68" y2="46"/>
            <line x1="32" y1="58" x2="58" y2="58"/>
            <line x1="32" y1="70" x2="50" y2="70" stroke="var(--accent)" stroke-width="2"/>
        </svg>
    """,
    "seal": """
        <svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.5"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
            <circle cx="50" cy="42" r="22"
                    opacity=".25" fill="currentColor" stroke="none"/>
            <circle cx="50" cy="42" r="22"/>
            <circle cx="50" cy="42" r="13" stroke="var(--accent)" stroke-width="2"/>
            <path d="M38 74 L32 92 L44 86 L50 92 L56 86 L68 92 L62 74"/>
        </svg>
    """,
    "network": """
        <svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.5"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
            <line x1="50" y1="26" x2="50" y2="78"/>
            <line x1="50" y1="26" x2="22" y2="62"/>
            <line x1="50" y1="26" x2="78" y2="62"/>
            <line x1="22" y1="62" x2="78" y2="62" stroke="var(--accent)" stroke-width="2"/>
            <circle cx="50" cy="22" r="6" fill="currentColor" opacity=".15"/>
            <circle cx="50" cy="22" r="6"/>
            <circle cx="22" cy="62" r="6" fill="currentColor" opacity=".15"/>
            <circle cx="22" cy="62" r="6"/>
            <circle cx="78" cy="62" r="6" fill="currentColor" opacity=".15"/>
            <circle cx="78" cy="62" r="6"/>
            <circle cx="50" cy="82" r="6" fill="var(--accent)" opacity=".15"/>
            <circle cx="50" cy="82" r="6" stroke="var(--accent)" stroke-width="2"/>
        </svg>
    """,
    "calendar": """
        <svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.5"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
            <rect x="18" y="22" width="64" height="62" rx="4"
                  opacity=".25" fill="currentColor" stroke="none"/>
            <rect x="18" y="22" width="64" height="62" rx="4"/>
            <line x1="18" y1="38" x2="82" y2="38"/>
            <line x1="32" y1="14" x2="32" y2="28"/>
            <line x1="68" y1="14" x2="68" y2="28"/>
            <circle cx="50" cy="60" r="7" fill="var(--accent)" opacity=".2"/>
            <circle cx="50" cy="60" r="7" stroke="var(--accent)" stroke-width="2"/>
        </svg>
    """,
    "building": """
        <svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.5"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
            <path d="M22 32 L50 14 L78 32 V84 H22 Z"
                  opacity=".25" fill="currentColor" stroke="none"/>
            <path d="M22 32 L50 14 L78 32"/>
            <rect x="22" y="32" width="56" height="52"/>
            <rect x="34" y="44" width="8" height="10"/>
            <rect x="58" y="44" width="8" height="10"/>
            <rect x="34" y="60" width="8" height="10"/>
            <rect x="58" y="60" width="8" height="10"/>
            <rect x="44" y="70" width="12" height="14" stroke="var(--accent)" stroke-width="2"/>
        </svg>
    """,
    "search-chart": """
        <svg viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.5"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
            <circle cx="42" cy="42" r="22"
                    opacity=".25" fill="currentColor" stroke="none"/>
            <circle cx="42" cy="42" r="22"/>
            <polyline points="30,52 38,42 46,46 56,32" stroke="var(--accent)" stroke-width="2"/>
            <line x1="58" y1="58" x2="76" y2="76"/>
        </svg>
    """,
}


@register.simple_tag
def illustration(name, *, size="6rem"):
    """Render an editorial line-art SVG by name.

    Usage::

        {% illustration "shield" %}
        {% illustration "scroll" size="8rem" %}

    Returns an empty string for unknown names (graceful degrade).
    """
    svg = ILLUSTRATIONS.get(name)
    if not svg:
        return ""
    return mark_safe(
        f'<span class="fw-illustration" style="--illustration-size:{size}">{svg}</span>'
    )


# ───────────────────────── Badge registry ──────────────────────────────────
#
# A semantic enum value (e.g. "approved", "high", "critical") is mapped to:
#   - variant: one of success | warning | danger | info | accent | secondary
#   - icon:    Bootstrap Icon name without the "bi-" prefix
#   - label:   user-facing localized text (overridable at call site)
#
# Callers that pass a `type=` argument get this mapping for free.
# Callers that pass explicit variant/icon/label override the registry.

BADGE_REGISTRY: dict[str, dict[str, tuple[str, str, object]]] = {
    "approval": {
        "approved": ("success", "check-circle", _("Approved")),
        "pending": ("warning", "clock", _("Pending approval")),
        "rejected": ("danger", "x-circle", _("Rejected")),
    },
    "severity": {
        "low": ("info", "info-circle", _("Low")),
        "medium": ("info", "circle", _("Medium")),
        "high": ("warning", "exclamation-triangle", _("High")),
        "critical": ("danger", "exclamation-octagon", _("Critical")),
    },
    "risk": {
        "negligible": ("secondary", "circle", _("Negligible")),
        "low": ("info", "circle", _("Low")),
        "moderate": ("info", "circle-fill", _("Moderate")),
        "high": ("warning", "exclamation-triangle", _("High")),
        "critical": ("danger", "exclamation-octagon", _("Critical")),
    },
    # One ordinal scale for priority, criticality, severity and impact, so a
    # "High" reads the same whatever field carries it.
    "level": {
        "negligible": ("secondary", "circle", _("Negligible")),
        "low": ("secondary", "arrow-down", _("Low")),
        "medium": ("info", "dash", _("Medium")),
        "high": ("warning", "arrow-up", _("High")),
        "critical": ("danger", "exclamation-octagon", _("Critical")),
    },
    "compliance": {
        "compliant": ("success", "check-circle", _("Compliant")),
        "strength": ("success", "star", pgettext_lazy("compliance", "Strength")),
        "partially_compliant": ("warning", "circle-half", _("Partially compliant")),
        "observation": ("warning", "eye", pgettext_lazy("compliance", "Observation")),
        "improvement_opportunity": ("warning", "lightbulb", _("Improvement opportunity")),
        "minor_non_conformity": ("danger", "exclamation-circle", _("Minor non-conformity")),
        "major_non_conformity": ("danger", "exclamation-octagon", _("Major non-conformity")),
        "non_compliant": ("danger", "x-circle", _("Non-compliant")),
        "evaluated": ("info", "calendar-check", _("Evaluation planned")),
        "not_assessed": ("secondary", "circle", _("Not assessed")),
        "not_applicable": ("secondary", "slash-circle", _("Not applicable")),
    },
    # Risk treatment posture: an undecided risk is the one that needs action.
    "treatment_decision": {
        "not_decided": ("danger", "question-circle", _("Not decided")),
        "accept": ("warning", "check2", _("Accept")),
        "mitigate": ("accent", "tools", _("Mitigate")),
        "transfer": ("info", "arrow-left-right", _("Transfer")),
        "avoid": ("success", "slash-circle", _("Avoid")),
    },
    # EBIOS RM 1-4 scales (gravity, likelihood, threat level, risk level).
    "ebios_scale": {
        "1": ("info", "circle", None),
        "2": ("info", "circle-fill", None),
        "3": ("warning", "exclamation-triangle", None),
        "4": ("danger", "exclamation-octagon", None),
    },
    "threat_zone": {
        "control": ("success", "shield-check", _("Control zone")),
        "monitoring": ("warning", "eye", _("Monitoring zone")),
        "danger": ("danger", "exclamation-octagon", _("Danger zone")),
    },
    # Categories, not statuses: they keep the identity colour (semantic
    # colours are reserved for statuses).
    "methodology": {
        "iso27005": ("accent", "diagram-2", _("ISO 27005")),
        "ebios_rm": ("accent", "diagram-2", _("EBIOS RM")),
    },
    "dic": {
        "confidentiality": ("accent", "lock", _("Confidentiality")),
        "integrity": ("accent", "check2-square", _("Integrity")),
        "availability": ("accent", "lightning", _("Availability")),
    },
    # Audit findings (compliance.FindingType) and corrective action
    # effectiveness (ISO 27001 clause 10.2 d).
    "finding": {
        "major_nc": ("danger", "exclamation-octagon", _("Major non-conformity")),
        "minor_nc": ("danger", "exclamation-circle", _("Minor non-conformity")),
        "observation": ("warning", "eye", pgettext_lazy("finding", "Observation")),
        "improvement": ("info", "lightbulb", _("Improvement opportunity")),
        "strength": ("success", "star", pgettext_lazy("finding", "Strength")),
    },
    "effectiveness": {
        "effective": ("success", "check-circle", pgettext_lazy("finding", "Effective")),
        "partially_effective": ("warning", "circle-half", pgettext_lazy("finding", "Partially effective")),
        "not_effective": ("danger", "x-circle", pgettext_lazy("finding", "Not effective")),
        "not_tested": ("secondary", "dash-circle", pgettext_lazy("control effectiveness", "Not tested")),
    },
    # Result of a control test run (controls module).
    "run_result": {
        "pass": ("success", "check-circle", pgettext_lazy("test result", "Pass")),
        "partial": ("warning", "circle-half", pgettext_lazy("test result", "Partial")),
        "fail": ("danger", "x-circle", pgettext_lazy("test result", "Fail")),
    },
    # Outcome of a continuity exercise (continuity module).
    "exercise_outcome": {
        "success": ("success", "check-circle", pgettext_lazy("exercise outcome", "Success")),
        "partial": ("warning", "circle-half", pgettext_lazy("exercise outcome", "Partial")),
        "fail": ("danger", "x-circle", pgettext_lazy("exercise outcome", "Fail")),
    },
    # Access log events and assistant feedback (labels from the choices).
    "access_event": {
        "login_success": ("success", "box-arrow-in-right", None),
        "passkey_login_success": ("success", "fingerprint", None),
        "login_failed": ("danger", "x-circle", None),
        "passkey_login_failed": ("danger", "x-circle", None),
        "account_locked": ("warning", "lock", None),
        "account_unlocked": ("info", "unlock", None),
        "impersonation_start": ("warning", "eye", None),
        "impersonation_stop": ("secondary", "eye-slash", None),
    },
    "feedback_rating": {
        "up": ("success", "hand-thumbs-up", None),
        "down": ("danger", "hand-thumbs-down", None),
    },
    # Incident response (the labels come from the choices: choice_badge).
    "tlp": {
        "clear": ("secondary", "eye", None),
        "green": ("success", "eye", None),
        "amber": ("warning", "eye-slash", None),
        "amber_strict": ("warning", "eye-slash", None),
        "red": ("danger", "eye-slash", None),
    },
    "notification_decision": {
        "undecided": ("warning", "question-octagon", None),
        "required": ("accent", "check2-square", None),
        "not_required": ("secondary", "slash-circle", None),
    },
    "triage_decision": {
        "incident": ("danger", "arrow-up-right-circle", None),
        "weakness": ("warning", "bug", None),
        "duplicate": ("secondary", "files", None),
        "false_positive": ("secondary", "slash-circle", None),
        "no_action": ("secondary", "dash-circle", None),
    },
    "response_action_status": {
        "planned": ("secondary", "calendar", None),
        "in_progress": ("accent", "play-circle", None),
        "done": ("success", "check-circle", None),
        "blocked": ("danger", "x-octagon", None),
        "cancelled": ("secondary", "x-circle", None),
    },
    "timeline_entry_type": {
        "correction": ("warning", "pencil-square", None),
    },
    "filing_outcome": {
        "sent": ("secondary", "send", None),
        "acknowledged": ("success", "check-circle", None),
        "information_requested": ("warning", "question-circle", None),
        "rejected": ("danger", "x-octagon", None),
        "superseded": ("secondary", "arrow-repeat", None),
    },
    # Documents : one addressee of an acknowledgement campaign (labels from the choices).
    "acknowledgement_status": {
        "pending": ("warning", "hourglass-split", None),
        "acknowledged": ("success", "check-circle", None),
        "excused": ("secondary", "person-dash", None),
        "expired": ("danger", "x-circle", None),
    },
    # Training : one enrolment of a training campaign (labels from the choices).
    "enrolment_status": {
        "pending": ("warning", "hourglass-split", None),
        "completed": ("success", "check-circle", None),
        "failed": ("danger", "x-octagon", None),
        "excused": ("secondary", "person-dash", None),
        "expired": ("danger", "x-circle", None),
    },
    # Webhooks : one delivery of an event (labels from the choices).
    "webhook_delivery": {
        "pending": ("warning", "hourglass-split", None),
        "delivered": ("success", "check-circle", None),
        "failed": ("danger", "x-octagon", None),
    },
    # Training : the derived status of a competency for a person (RG-TRN-14).
    "competency_status": {
        "up_to_date": ("success", "check-circle", _("Up to date")),
        "expiring": ("warning", "hourglass-split", _("Expiring")),
        "expired": ("danger", "calendar-x", pgettext_lazy("competency", "Expired")),
        "missing": ("secondary", "dash-circle", _("Missing")),
    },
    "issue_status": {
        "identified": ("secondary", "circle", _("Identified")),
        "active": ("warning", "activity", _("Active")),
        "monitored": ("info", "eye", _("Monitored")),
        "closed": ("success", "lock", _("Closed")),
    },
    "objective_status": {
        "draft": ("secondary", "pencil", _("Draft")),
        "active": ("info", "play-circle", _("Active")),
        "achieved": ("success", "check-circle", _("Achieved")),
        "not_achieved": ("danger", "x-circle", _("Not achieved")),
        "cancelled": ("secondary", "x-octagon", _("Cancelled")),
    },
    "status": {
        # Generic workflow statuses that show up across the app
        "draft": ("secondary", "pencil", _("Draft")),
        "new": ("secondary", "circle", _("New")),
        "planned": ("info", "calendar-check", _("Planned")),
        "in_progress": ("warning", "play-circle", _("In progress")),
        "in_preparation": ("info", "hourglass-split", _("In preparation")),
        "under_review": ("info", "eye", _("Under review")),
        "to_define": ("secondary", "three-dots", _("To define")),
        "active": ("success", "check-circle", _("Active")),
        "validated": ("success", "check-circle", _("Validated")),
        "approved": ("success", "check-circle", _("Approved")),
        "closed": ("success", "lock", _("Closed")),
        "held": ("success", "check-circle", _("Held")),
        "completed": ("success", "check-circle", _("Completed")),
        "rejected": ("danger", "x-circle", _("Rejected")),
        "cancelled": ("danger", "x-octagon", _("Cancelled")),
        "overdue": ("danger", "alarm", _("Overdue")),
        "archived": ("secondary", "archive", _("Archived")),
        "inactive": ("secondary", "pause-circle", _("Inactive")),
        "not_started": ("secondary", "circle", _("Not started")),
        "identified": ("info", "search", _("Identified")),
        "under_evaluation": ("info", "hourglass-split", _("Under evaluation")),
        "suspended": ("warning", "pause-circle", _("Suspended")),
        "expired": ("warning", "calendar-x", _("Expired")),
        "terminated": ("secondary", "x-circle", _("Terminated")),
        "decommissioned": ("secondary", "power", _("Decommissioned")),
        "deprecated": ("secondary", "archive", _("Deprecated")),
        "superseded": ("secondary", "arrow-repeat", _("Superseded")),
        "pending": ("secondary", "clock", None),
        "proposed": ("info", "lightbulb", None),
        "implemented": ("success", "check-circle", None),
        "generating": ("info", "hourglass-split", None),
        "failed": ("danger", "x-octagon", None),
    },
}


def _resolve_badge(value: str, type_: str | None) -> tuple[str, str, object | None]:
    if not type_:
        return ("secondary", "circle", None)
    bucket = BADGE_REGISTRY.get(type_, {})
    return bucket.get(str(value), ("secondary", "circle", None))


# ───────────────────────── Tags ────────────────────────────────────────────


@register.inclusion_tag("components/badge.html")
def badge(value=None, *, type=None, variant=None, icon=None, label=None, classes=""):
    """Render a semantic status badge.

    Two calling styles:

    Registry: ``{% badge risk.priority type="severity" %}``
        Looks up (variant, icon, label) in BADGE_REGISTRY[type][value].

    Explicit: ``{% badge variant="success" icon="check" label=my_label %}``
        Use to bypass the registry. ``value`` is optional and ignored.

    Parameters can be mixed - explicit arguments always win over the
    registry lookup. ``label`` defaults to the registry label (translated)
    when omitted; pass ``label=value`` to fall back to the raw value.
    """
    reg_variant, _reg_icon, reg_label = _resolve_badge(value, type)
    final_variant = variant or reg_variant
    # Every badge is a dot pill; an icon replaces the dot only when the caller
    # asks for one, so the same value reads the same wherever it appears.
    final_icon = icon or None
    final_label = label if label is not None else (reg_label if reg_label is not None else value)
    return {
        "variant": final_variant,
        "icon": final_icon,
        "label": final_label,
        "classes": classes,
    }


# ── Mineral components ─────────────────────────────────────────────────
# Gauges, risk-grid cells and pebbles take a unique rounded outline drawn
# from a seed (core/minerals.py). Buttons and cards stay regular.

# The fill of a gauge, per tone : the status fills, the identity blue for a
# plain progress.
GAUGE_TONES = {
    "accent": "var(--accent)",
    "info": "var(--accent)",
    "primary": "var(--accent)",
    "success": "var(--success)",
    "warning": "var(--warning)",
    "danger": "var(--danger)",
    "secondary": "var(--hatch)",
    "neutral": "var(--text-muted)",
}


def _mineral_key(context, kind, key):
    """The seed of a mineral element : its own key, else its rank on the page.

    A key names what the element stands for (a record, a cell, a row), so
    the shape follows it from page to page. Without one, the element takes
    its rank among the elements of its kind on the page : stable for a page,
    and two elements of one page never share it.
    """
    if key not in (None, ""):
        return f"{kind}:{key}"
    from core.minerals import page_key

    ranked = page_key(kind)
    if ranked is not None:
        return ranked
    if context is None:
        return f"{kind}:"
    counters = context.render_context.setdefault("_cairn_mineral_counters", {})
    counters[kind] = counters.get(kind, 0) + 1
    request = context.get("request")
    path = getattr(request, "path", "")
    return f"{kind}:{path}:{counters[kind]}"


@register.simple_tag(takes_context=True)
def pebble(context, key=None):
    """``style="{% pebble obj.pk %}"`` : the outline of a pebble.

    For a level badge, a checkbox, a lifecycle marker, a matrix marker or an
    avatar : eight elliptical radii between 36 and 64 %, unique per key.
    """
    from core.minerals import pebble as shape

    return f"border-radius:{shape(_mineral_key(context, 'pebble', key))};"


@register.simple_tag(takes_context=True)
def pill(context, key=None):
    """``style="{% pill %}"`` : the outline of a long pebble.

    For a badge, a reference, a tag or a key : rounded ends of 8 to 15 px
    across, each corner its own, unique per key (else per rank on the page).
    """
    return pill_style(_mineral_key(context, "pill", key))


def pill_style(seed=None):
    """The ``border-radius`` declaration of a pill, for a tag written in Python."""
    from core.minerals import pill as shape

    if seed is None:
        seed = _mineral_key(None, "pill", None)
    return f"border-radius:{shape(seed)};"


@register.simple_tag(takes_context=True)
def rock(context, key=None):
    """``style="{% rock 'current' 4 3 %}"`` : the outline of a cut stone.

    For a cell of a risk grid : a square whose corners are each rounded
    differently (6 to 17 px), unique per key (the grid and the coordinates).
    """
    from core.minerals import rock as shape

    return f"border-radius:{shape(_mineral_key(context, 'rock', key))};"


def _percent(value):
    try:
        number = float(value) if value not in (None, "") else 0.0
    except (TypeError, ValueError):
        number = 0.0
    return max(0.0, min(100.0, number))


@register.simple_tag(takes_context=True)
def gauge_mask(context, key=None):
    """``style="--gauge-mask:{% gauge_mask 'overall' %}"`` : the outline of a gauge.

    For a gauge whose markup a widget writes itself (a marker the page's
    script moves); otherwise use ``{% gauge %}``.
    """
    from core.minerals import gauge_mask as shape

    return shape(_mineral_key(context, "gauge", key))


@register.inclusion_tag("components/gauge.html", takes_context=True)
def gauge(context, pct, *, key=None, tone="accent", label=None, target=None, size=None, show_value=False):
    """``{% gauge 62 key=framework.pk label=_("62 % compliant") %}`` : a mineral gauge.

    One continuous bar, 10 px high (14 px with ``size="lg"``), whose outline
    is a smooth irregular stratum unique to ``key`` (core.minerals). The fill
    ends round; ``tone`` picks its colour (accent, success, warning, danger).
    ``target`` (0-100) draws a tick across the bar where the objective sits.
    ``label`` is its accessible name (the value by default); ``show_value``
    prints the percentage beside it.
    """
    from core.minerals import gauge_mask

    value = _percent(pct)
    return {
        "pct": round(value),
        "width": f"{value:.1f}",
        "fill": GAUGE_TONES.get(tone, GAUGE_TONES["accent"]),
        "mask": gauge_mask(_mineral_key(context, "gauge", key)),
        "label": label if label is not None else f"{round(value)}%",
        "target": None if target in (None, "") else f"{_percent(target):.1f}",
        "large": size == "lg",
        "show_value": show_value,
    }


@register.inclusion_tag("components/stacked_gauge.html", takes_context=True)
def stacked_gauge(context, *, compliant=0, non_compliant=0, not_assessed=0, key=None, label=None):
    """``{% stacked_gauge compliant=12 non_compliant=3 not_assessed=5 key=fw.pk %}``.

    The mineral gauge split into compliant (success), non-compliant (danger)
    and not assessed (hatch) parts, joined by 2 px gaps. ``label`` is its
    accessible name.
    """
    from core.minerals import gauge_mask

    from django.utils.translation import gettext

    parts = []
    for count, fill, name in (
        (compliant, "var(--success)", gettext("Compliant")),
        (non_compliant, "var(--danger)", gettext("Non-compliant")),
        (not_assessed, "var(--hatch)", gettext("Not assessed")),
    ):
        try:
            number = max(0, int(count or 0))
        except (TypeError, ValueError):
            number = 0
        parts.append({"count": number, "fill": fill, "name": name})
    return {
        "parts": [part for part in parts if part["count"]],
        "mask": gauge_mask(_mineral_key(context, "gauge", key)),
        # Without a label, the gauge names its parts : an image needs a name.
        "label": label or ", ".join(f"{part['name']} : {part['count']}" for part in parts),
    }


@register.inclusion_tag("components/progress_bar.html", takes_context=True)
def progress_bar(context, pct, *, scheme="progress", variant=None, title=None, count=None, total=None, key=None):
    """Render a standard progress : a mineral gauge and its percentage beside it.

    pct      : percentage value (0-100); rounded for display and width.
    scheme   : colour scheme when ``variant`` is not given -
               "progress" (>=100 success, >=50 accent, else warning) or
               "score" (>=80 success, >=50 warning, else danger).
    variant  : explicit colour (e.g. "info") to bypass the scheme.
    title    : tooltip on the gauge; if omitted and ``count``/``total`` are
               given, defaults to ``"count/total"``.
    key      : the seed of the gauge's outline (the record it measures);
               without one, its rank on the page.
    """
    from core.minerals import gauge_mask

    value = _percent(pct)
    if variant is None:
        if scheme == "score":
            variant = "success" if value >= 80 else "warning" if value >= 50 else "danger"
        else:
            variant = "success" if value >= 100 else "info" if value >= 50 else "warning"
    if title is None and count is not None and total is not None:
        title = f"{count}/{total}"
    return {
        "pct": round(value),
        "width": f"{value:.1f}",
        "fill": GAUGE_TONES.get(variant, GAUGE_TONES["accent"]),
        "mask": gauge_mask(_mineral_key(context, "gauge", key)),
        "title": title,
    }


@register.inclusion_tag("components/empty_state.html")
def empty_state(*, icon=None, illustration=None, title=None, message=None, cta_url=None, cta_label=None, cta_modal=False, cta_icon="plus-lg", colspan=None, compact=False):
    """Render a standardized empty state.

    Use inside a ``<tbody>`` by setting ``colspan`` to the number of
    columns; otherwise render at block level.

    A page with nothing to show says what the thing is and offers the act
    that makes the first one : ``cta_url`` + ``cta_label``, with
    ``cta_modal=True`` when the URL is a form that opens in the dialog (the
    link keeps its ``href``, so it still works without scripts). Pass them
    only when the user may perform the act. ``cta_icon`` is the plus of a
    creation by default; a link that leads elsewhere takes ``arrow-right``.

    By default (no ``icon`` and no ``illustration``), only the title +
    message + optional CTA render - the brand-default plain variant.
    Pass ``icon="folder-check"`` to add a Bootstrap Icon, or
    ``illustration="shield"`` (any key in ``ILLUSTRATIONS``) to render
    the editorial line-art illustration - reserve those for empty states
    that benefit from extra character.
    """
    illustration_svg = None
    if illustration and illustration in ILLUSTRATIONS:
        illustration_svg = mark_safe(ILLUSTRATIONS[illustration])
    return {
        "icon": icon,
        "illustration_svg": illustration_svg,
        "title": title,
        "message": message,
        "cta_url": cta_url,
        "cta_label": cta_label,
        "cta_modal": bool(cta_modal),
        "cta_icon": cta_icon,
        "colspan": colspan,
        "compact": bool(compact),
    }


# Query parameters that order or page a list without narrowing it.
_NOT_A_FILTER = frozenset({"sort", "order", "page", "per_page", "partial"})


@register.inclusion_tag("components/list_empty.html", takes_context=True)
def list_empty(context, *, title, message, colspan, create_url=None, create_label=None, permission=None):
    """``{% list_empty %}`` : the empty row of a register.

    A register with nothing in it says what the thing is, in a sentence a
    newcomer understands, and offers to create the first one (``create_url``,
    opened in the dialog) when the user holds ``permission``. The same table
    emptied by a search or a filter says that instead, and offers nothing to
    create : the record looked for may well exist.

    Usage, as the ``{% empty %}`` of the rows partial::

        {% url 'context:scope-create' as create_url %}
        {% list_empty title=_("No scope yet.") message=_("...") colspan=7 create_url=create_url create_label=_("New scope") permission="context.scope.create" %}
    """
    request = context.get("request")
    narrowed = False
    can_create = False
    if request is not None:
        narrowed = any(
            value.strip()
            for key in request.GET
            if key not in _NOT_A_FILTER
            for value in request.GET.getlist(key)
        )
        user = getattr(request, "user", None)
        if create_url and user is not None and user.is_authenticated:
            can_create = not permission or user.has_perm(permission)
    return {
        "narrowed": narrowed,
        "title": title,
        "message": message,
        "colspan": colspan,
        "create_url": create_url if can_create else None,
        "create_label": create_label,
    }


@register.inclusion_tag("components/kpi_card.html")
def kpi_card(*, icon, value, label, variant="accent", trend=None, trend_label=None, href=None):
    """Render a KPI / stat card.

    ``variant`` selects the colored icon background: accent | success |
    warning | danger | info | secondary.

    ``trend`` is an optional numeric delta. ``trend_label`` describes
    what the delta is relative to (e.g. "vs last month").
    """
    trend_direction = None
    if trend is not None:
        try:
            t = float(trend)
            trend_direction = "up" if t > 0 else "down" if t < 0 else "flat"
        except (TypeError, ValueError):
            trend_direction = None
    return {
        "icon": icon,
        "value": value,
        "label": label,
        "variant": variant,
        "trend": trend,
        "trend_label": trend_label,
        "trend_direction": trend_direction,
        "href": href,
    }


@register.inclusion_tag("components/filter_chip.html", takes_context=True)
def filter_chip(context, *, label, param, value, count=None, icon=None, variant="accent"):
    """Render a single filter chip that toggles a query parameter.

    The chip is active when the current request has ``?<param>=<value>``.
    Clicking the chip toggles the param off (adds if absent, removes if
    present), preserving all other query parameters.
    """
    request = context.get("request")
    current = ""
    if request is not None:
        current = str(request.GET.get(param, ""))
    is_active = current == str(value)
    # Build the toggled URL by mutating only this param
    if request is not None:
        qs = request.GET.copy()
        if is_active:
            qs.pop(param, None)
        else:
            qs[param] = str(value)
        qs.pop("page", None)
        url = f"{request.path}?{qs.urlencode()}" if qs else request.path
    else:
        url = "#"
    return {
        "label": label,
        "url": url,
        "is_active": is_active,
        "count": count,
        "icon": icon,
        "variant": variant,
    }


@register.tag(name="page_header")
def do_page_header(parser, token):
    """Block tag that renders a standardized page header.

    Usage::

        {% page_header "Risk register" subtitle="ISO 27005" %}
          <a href="..." class="btn btn-primary">...</a>
        {% endpage_header %}

    The block content is injected into the right-hand action slot.
    """
    bits = token.split_contents()[1:]
    title_expr = None
    kwargs = {}
    for bit in bits:
        if "=" in bit:
            k, v = bit.split("=", 1)
            kwargs[k.strip()] = parser.compile_filter(v.strip())
        else:
            if title_expr is None:
                title_expr = parser.compile_filter(bit)
    nodelist = parser.parse(("endpage_header",))
    parser.delete_first_token()
    return PageHeaderNode(title_expr, kwargs, nodelist)


# Titles longer than this many characters render at the smaller record size.
PAGE_TITLE_LONG_FROM = 32


class PageHeaderNode(template.Node):
    def __init__(self, title_expr, kwargs, nodelist):
        self.title_expr = title_expr
        self.kwargs = kwargs
        self.nodelist = nodelist

    def render(self, context):
        title = self.title_expr.resolve(context) if self.title_expr else ""
        resolved_kwargs = {k: v.resolve(context) for k, v in self.kwargs.items()}
        actions_html = self.nodelist.render(context).strip()
        accent = resolved_kwargs.get("accent")
        if accent is not None:
            accent = str(accent)
            if accent not in MODULE_ACCENTS:
                accent = None
        # The eyebrow renders as a breadcrumb that mirrors the sidebar tree.
        # Preferred form: `nav="<list-url-name>"` resolves the menu ancestry
        # from core.navigation.NAV_TREE (section / group as non-clickable
        # crumbs, the leaf list as a link), then appends the parent crumb
        # (parent_label/parent_url) for nested entities and the item's
        # reference (or title) as the final, current crumb. On the list page
        # itself the leaf is the current crumb and nothing is appended.
        # Legacy form (eyebrow_url / breadcrumb) is kept as a fallback; with
        # neither, it falls back to the plain eyebrow.
        eyebrow = resolved_kwargs.get("eyebrow")
        eyebrow_url = resolved_kwargs.get("eyebrow_url")
        parent_label = resolved_kwargs.get("parent_label")
        parent_url = resolved_kwargs.get("parent_url")
        extra = resolved_kwargs.get("breadcrumb") or []
        nav = resolved_kwargs.get("nav")
        reference = resolved_kwargs.get("reference")
        crumbs = None
        switcher = []
        if nav and nav in NAV_TREE:
            section, group, leaf_label = NAV_TREE[nav]
            request = context.get("request")
            try:
                list_url = reverse(nav)
            except NoReverseMatch:
                list_url = None
            on_list_page = bool(request and list_url and request.path == list_url)
            crumbs = []
            if section:
                crumbs.append({"label": gettext(section), "url": None})
            if group:
                # The assistant's group label is the configurable brand name
                # (ASSISTANT_NAME, default "Ask Cairn") so the breadcrumb matches
                # the renamed sidebar group.
                if nav.startswith("assistant:"):
                    group_label = context.get("ASSISTANT_NAME") or gettext(group)
                else:
                    group_label = gettext(group)
                crumbs.append({"label": group_label, "url": None})
            if on_list_page:
                crumbs.append({"label": gettext(leaf_label), "url": None})
                # One subject, several lists (the indicators, the dependencies) :
                # the list page switches between them. Not on a page pinned in
                # its compact form, which has no room for a second row.
                if group and request is not None and not resolved_kwargs.get("compact"):
                    for view_label, view_name in nav_views(nav, request.user):
                        try:
                            view_url = reverse(view_name)
                        except NoReverseMatch:
                            continue
                        switcher.append({
                            "label": gettext(view_label),
                            "url": view_url,
                            "current": view_name == nav,
                        })
            else:
                crumbs.append({"label": gettext(leaf_label), "url": list_url})
                if parent_label:
                    crumbs.append({"label": parent_label, "url": parent_url})
                # Self-nested entities (e.g. scopes) pass their ancestor chain
                # as `breadcrumb`, inserted between the list and the current item.
                crumbs.extend(extra)
                final = reference or title
                if final:
                    crumbs.append({"label": final, "url": None})
        elif eyebrow_url or parent_label or extra:
            crumbs = []
            if eyebrow:
                crumbs.append({"label": eyebrow, "url": eyebrow_url})
            if parent_label:
                crumbs.append({"label": parent_label, "url": parent_url})
            crumbs.extend(extra)
        # On detail pages, surface who last touched the object and when, shown in
        # the header just before the action buttons. The "who" comes from the
        # latest simple-history record (history_user); the "when" from the
        # object's updated_at (falling back to the record's history_date).
        # Gated on BaseDetailView so lists, forms and other pages never show it.
        modified_by = None
        modified_at = None
        obj = context.get("object")
        if obj is not None and isinstance(context.get("view"), BaseDetailView) and hasattr(obj, "history"):
            try:
                last = obj.history.first()
            except Exception:
                last = None
            if last is not None:
                modified_by = getattr(last, "history_user", None)
                modified_at = getattr(obj, "updated_at", None) or getattr(last, "history_date", None)
        with context.push(
            title=title,
            # A record name is a sentence : past this length it steps down a
            # size so it holds on one or two lines (see .page-header__title--long).
            long_title=len(str(title or "")) > PAGE_TITLE_LONG_FROM,
            subtitle=resolved_kwargs.get("subtitle"),
            reference=resolved_kwargs.get("reference"),
            icon=resolved_kwargs.get("icon"),
            logo=resolved_kwargs.get("logo"),
            accent=accent,
            eyebrow=eyebrow,
            crumbs=crumbs,
            switcher=switcher,
            modified_by=modified_by,
            modified_at=modified_at,
            # When set, the bar renders in its compact (collapsed) form from the
            # start and stays there - used by full-height pages (e.g. the
            # dependency graph) that do not scroll, to reclaim vertical space.
            compact=bool(resolved_kwargs.get("compact")),
            actions_html=mark_safe(actions_html) if actions_html else "",
        ):
            tpl = context.template.engine.get_template("components/page_header.html")
            return tpl.render(context)


@register.tag(name="sidebar_card")
def do_sidebar_card(parser, token):
    """Block tag that renders a sidebar card for 2-column detail pages.

    Usage::

        {% sidebar_card "Status" icon="info-circle" %}
          ...sidebar body...
        {% endsidebar_card %}
    """
    bits = token.split_contents()[1:]
    title_expr = None
    kwargs = {}
    for bit in bits:
        if "=" in bit:
            k, v = bit.split("=", 1)
            kwargs[k.strip()] = parser.compile_filter(v.strip())
        else:
            if title_expr is None:
                title_expr = parser.compile_filter(bit)
    nodelist = parser.parse(("endsidebar_card",))
    parser.delete_first_token()
    return SidebarCardNode(title_expr, kwargs, nodelist)


class SidebarCardNode(template.Node):
    def __init__(self, title_expr, kwargs, nodelist):
        self.title_expr = title_expr
        self.kwargs = kwargs
        self.nodelist = nodelist

    def render(self, context):
        title = self.title_expr.resolve(context) if self.title_expr else ""
        resolved_kwargs = {k: v.resolve(context) for k, v in self.kwargs.items()}
        body_html = self.nodelist.render(context)
        with context.push(
            title=title,
            icon=resolved_kwargs.get("icon"),
            sticky=resolved_kwargs.get("sticky", True),
            body_html=mark_safe(body_html),
        ):
            tpl = context.template.engine.get_template("components/sidebar_card.html")
            return tpl.render(context)


@register.inclusion_tag("components/confirm_delete.html")
def confirm_delete(*, url, name=None, label=None, classes="btn btn-sm btn-outline-danger", icon="trash"):
    """Render a delete button + confirmation modal pair.

    Usage::

        {% confirm_delete url=risk.delete_url name=risk.reference label=_("Delete") %}

    The button opens an inline modal that requires the user to type the
    object name (or just click confirm if ``name`` is empty). Submission
    is HTMX-driven (DELETE verb) so the row can be swapped out.
    """
    modal_id = f"confirm-del-{uuid.uuid4().hex[:8]}"
    return {
        "url": url,
        "name": name,
        "label": label or _("Delete"),
        "classes": classes,
        "icon": icon,
        "modal_id": modal_id,
    }


@register.inclusion_tag("components/bulk_actions_bar.html")
def bulk_actions_bar(*, target_id, actions, label=None):
    """Render a floating bulk-actions bar.

    ``target_id`` is the id of the container holding row checkboxes
    (the bar listens for change events on it). ``actions`` is an
    iterable of dicts with: ``label``, ``url``, ``variant`` (one of
    primary | danger | success | secondary), ``icon``, ``confirm``
    (optional confirmation message).
    """
    return {
        "target_id": target_id,
        "actions": actions,
        "label": label or _("selected"),
    }


# ═════════════════════════ Layout & content primitives ═════════════════════
#
# The building blocks of every detail page and content card. Each one owns
# its markup and CSS (static/css/cairn/10-framework.css) so templates compose
# them instead of re-typing card / dl / badge markup. The catalogue, with
# usage and anatomy, is docs/sdk/ui-components.md; /styleguide/ renders them.

# The dash is seen, the words are read : a name on a span with no role is not
# announced (core/tests/markup_audit.py), the reader would hear "dash".
_DASH_HTML = (
    '<span class="ui-dash"><span aria-hidden="true">-</span>'
    '<span class="visually-hidden">{label}</span></span>'
)


def _dash():
    return mark_safe(_DASH_HTML.format(label=gettext("Not set")))


def _is_blank(value) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if hasattr(value, "exists") and callable(value.exists):  # a QuerySet / manager
        try:
            return not value.exists()
        except TypeError:
            return False
    try:
        return len(value) == 0
    except TypeError:
        return False


@register.simple_tag
def dash():
    """The single "no value" marker: ``{% dash %}``.

    Always use it (or ``|or_dash``) for an empty field, never a bare "-",
    "N/A" or "None", so empty values read the same on every page and are
    announced as "Not set" to screen readers.
    """
    return _dash()


@register.filter
def rich(value):
    """``{{ obj.description|rich }}``: stored rich text, sanitized at render time.

    The pell editor's output is stored as submitted (forms, REST and MCP all
    write it), so it is never trusted : only the editor's formatting tags
    survive, every attribute but a safe ``<a href>`` is dropped and active
    content (scripts, styles, frames, forms) is discarded. Never render a
    user-authored field with ``|safe``.

    A field also holds plain text : a transition comment folded into it, a
    value written through the REST API or the MCP server, a row written
    before the editor. Text with no markup keeps its line breaks, escaped,
    where the sanitizer would have run its paragraphs together.
    """
    from django.utils.html import escape
    from django.utils.text import normalize_newlines

    from trust_center.sanitizers import clean_html

    if _is_blank(value):
        return ""
    text = str(value)
    if not _MARKUP.search(text):
        # One line reads as it did; a line break stays one (<br>).
        return mark_safe(normalize_newlines(escape(text)).replace("\n", "<br>"))  # noqa: S308 - escaped above
    return mark_safe(clean_html(text))  # noqa: S308 - sanitized by clean_html


# An opening or closing tag, a comment or an entity : the value is markup.
_MARKUP = re.compile(r"<[A-Za-z/!]|&[A-Za-z#][A-Za-z0-9]*;")


@register.filter
def or_dash(value):
    """``{{ obj.start_date|or_dash }}``: the value, or the dash when empty."""
    if _is_blank(value):
        return _dash()
    return value


# ───────────────────────── Slots ───────────────────────────────────────────


class SlotNode(template.Node):
    """A named region of a container tag: ``{% slot rail %}...{% endslot %}``.

    Renders nothing in place. The enclosing container (``detail_layout``,
    ``section_card``) collects its top-level slots and renders each one in
    the right spot of its own markup.
    """

    def __init__(self, name, nodelist):
        self.name = name
        self.nodelist = nodelist

    def render(self, context):
        return ""


@register.tag(name="slot")
def do_slot(parser, token):
    bits = token.split_contents()
    if len(bits) != 2:
        raise template.TemplateSyntaxError("{% slot %} takes exactly one name, e.g. {% slot actions %}")
    nodelist = parser.parse(("endslot",))
    parser.delete_first_token()
    return SlotNode(bits[1], nodelist)


def _parse_tag(parser, token, end=None):
    """Split a tag into compiled positional args, kwargs and (optionally) its body."""
    args, kwargs = [], {}
    for bit in token.split_contents()[1:]:
        if "=" in bit and not bit.startswith(("'", '"', "_(")):
            k, v = bit.split("=", 1)
            kwargs[k.strip()] = parser.compile_filter(v.strip())
        else:
            args.append(parser.compile_filter(bit))
    nodelist = None
    if end:
        nodelist = parser.parse((end,))
        parser.delete_first_token()
    return args, kwargs, nodelist


def _render_with_slots(nodelist, context):
    """Render a body, returning (main_html, {slot_name: html})."""
    slots = {}
    parts = []
    for node in nodelist:
        if isinstance(node, SlotNode):
            slots[node.name] = node.nodelist.render(context).strip()
        else:
            parts.append(node.render_annotated(context))
    return "".join(parts).strip(), slots


class _ComponentNode(template.Node):
    """Base for block components: resolve args, render body + slots, render a template."""

    template_name = ""

    def __init__(self, args, kwargs, nodelist):
        self.args = args
        self.kwargs = kwargs
        self.nodelist = nodelist

    def get_context(self, args, kwargs, body, slots):  # pragma: no cover - abstract
        raise NotImplementedError

    def render(self, context):
        args = [a.resolve(context) for a in self.args]
        kwargs = {k: v.resolve(context) for k, v in self.kwargs.items()}
        body, slots = _render_with_slots(self.nodelist, context) if self.nodelist is not None else ("", {})
        values = self.get_context(args, kwargs, body, slots)
        if values is None:
            return ""
        with context.push(**values):
            return context.template.engine.get_template(self.template_name).render(context)


# ───────────────────────── Detail layout ───────────────────────────────────


class DetailLayoutNode(_ComponentNode):
    template_name = "components/detail_layout.html"

    def get_context(self, args, kwargs, body, slots):
        return {
            "main_html": mark_safe(body),
            "rail_html": mark_safe(slots.get("rail", "")),
            "rail_label": kwargs.get("rail_label") or _("Key figures"),
        }


@register.tag(name="detail_layout")
def do_detail_layout(parser, token):
    """The detail page body: main column plus an optional key-figures rail.

    Usage::

        {% detail_layout %}
          {% slot rail %}
            {% kpi_tile _("Expiry date") certificate.expiry_date icon="calendar-check" tone="success" %}
          {% endslot %}
          {% section_card _("Description") icon="text-left" %}...{% endsection_card %}
        {% enddetail_layout %}

    Below 1800 px the rail sits above the content as a wrapping row of
    tiles; from 1800 px it becomes a sticky right-hand column.
    """
    args, kwargs, nodelist = _parse_tag(parser, token, "enddetail_layout")
    return DetailLayoutNode(args, kwargs, nodelist)


# ───────────────────────── KPI tile ────────────────────────────────────────

KPI_TONES = ("accent", "success", "warning", "danger", "info", "neutral")


@register.inclusion_tag("components/kpi_tile.html")
def kpi_tile(label, value=None, *, icon=None, tone="accent", href=None, suffix=None, size=None):
    """One key figure, for a list rail or a detail rail.

    ``tone`` is one of accent | success | warning | danger | info | neutral.
    ``size`` is "lg" for a number and "sm" for a word or a date; it is
    inferred from the value when omitted. An empty value renders the dash.
    """
    if tone not in KPI_TONES:
        tone = "neutral" if tone in ("secondary", "muted") else "accent"
    if size not in ("lg", "sm"):
        size = "lg" if isinstance(value, (int, float)) and not isinstance(value, bool) else "sm"
    return {
        "label": label,
        "value": _dash() if _is_blank(value) else value,
        "icon": icon,
        "tone": tone,
        "href": href,
        "suffix": suffix,
        "size": size,
    }


# ───────────────────────── Section card ────────────────────────────────────


# Rows a clamped section card shows before its "Show all" button. The CSS
# rule (.section-card--clamp in 10-framework.css) hides from the next one on :
# change both together.
SECTION_CLAMP_ROWS = 8


class SectionCardNode(_ComponentNode):
    template_name = "components/section_card.html"

    def get_context(self, args, kwargs, body, slots):
        if not body and kwargs.get("hide_empty"):
            return None
        title = args[0] if args else kwargs.get("title")
        count = kwargs.get("count")
        # A long list inside a detail page is cut to its first rows, the rest
        # one click away : the page stays a page about the record, not a
        # register. Only worth a button when rows are actually hidden.
        clamped = bool(kwargs.get("clamp")) and isinstance(count, int) and count > SECTION_CLAMP_ROWS
        return {
            "title": title,
            "icon": kwargs.get("icon"),
            "count": count,
            "clamped": clamped,
            "card_id": kwargs.get("id"),
            "collapsible": bool(kwargs.get("collapsible")),
            "open": kwargs.get("open", True),
            "flush": bool(kwargs.get("flush")),
            "classes": kwargs.get("classes") or "",
            "body_html": mark_safe(body),
            "actions_html": mark_safe(slots.get("actions", "")),
            "footer_html": mark_safe(slots.get("footer", "")),
        }


@register.tag(name="section_card")
def do_section_card(parser, token):
    """A titled content card: the unit every detail page is built from.

    Usage::

        {% section_card _("Linked risks") icon="exclamation-triangle" count=risks|length %}
          {% slot actions %}<button class="btn btn-sm btn-secondary">...</button>{% endslot %}
          ...body...
        {% endsection_card %}

    Options: ``count`` (a pill after the title), ``collapsible=True`` with
    ``open=False`` (a native ``<details>``), ``flush=True`` (no body padding,
    for a table that runs edge to edge), ``hide_empty=True`` (render nothing
    when the body is empty), ``clamp=True`` (with ``count`` : show the first
    rows of a long table, or of a ``data-clamp-items`` list, behind a "Show
    all" button), ``id``. Slots: ``actions`` (right of the title), ``footer``.
    """
    args, kwargs, nodelist = _parse_tag(parser, token, "endsection_card")
    return SectionCardNode(args, kwargs, nodelist)


def _nav_sections(context):
    """The sections the user may open, computed once per request.

    The sidebar and the dashboard render them : the permission checks run once.
    """
    from core.navigation import visible_menu

    request = context.get("request")
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return []
    cached = getattr(request, "_cairn_nav_sections", None)
    if cached is None:
        cached = visible_menu(user, context)
        request._cairn_nav_sections = cached
    return cached


# The sections set apart at the foot of the sidebar, after a separator : set
# up once, then rarely opened.
SIDEBAR_TAIL = ("reference", "administration")


@register.inclusion_tag("includes/sidebar_menu.html", takes_context=True)
def sidebar_menu(context):
    """``{% sidebar_menu %}`` : the modules of the sidebar, one level.

    Rendered from ``core.navigation.MENU``, the single declaration of the
    navigation, which the breadcrumbs are derived from as well. Each module
    is an icon and a name; its pages ship hidden beneath it, and the script
    after the sidebar opens the list of the module holding the current page.
    """
    sections = _nav_sections(context)
    tail = next((section["key"] for section in sections if section["key"] in SIDEBAR_TAIL), None)
    return {"nav_sections": sections, "separator_before": tail}


@register.inclusion_tag("includes/scope_selector.html", takes_context=True)
def scope_selector(context):
    """``{% scope_selector %}`` : the scope the interface is focused on.

    Offered only to a user who reaches more than one scope; choosing one
    narrows the registers and the counters of the sidebar to it and its
    sub-scopes (``core/scope_focus.py``).
    """
    from core.scope_focus import focused_scope, reachable_scopes

    request = context.get("request")
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"scopes": []}
    scopes = list(reachable_scopes(user)[:201])
    if len(scopes) < 2:
        return {"scopes": []}
    # In the order of the tree : a scope under its parent, indented by its
    # depth among the scopes offered (a parent out of reach is not shown).
    by_pk = {scope.pk: scope for scope in scopes}

    def path(scope):
        names, seen = [], set()
        while scope is not None and scope.pk not in seen:
            seen.add(scope.pk)
            names.insert(0, scope.name.casefold())
            scope = by_pk.get(scope.parent_scope_id)
        return names

    for scope in scopes:
        scope.tree_path = path(scope)
        scope.tree_depth = min(len(scope.tree_path) - 1, 3)
    scopes.sort(key=lambda scope: scope.tree_path)
    return {
        "scopes": scopes,
        "focused": focused_scope(request),
        "next": request.get_full_path(),
        "csrf_token": context.get("csrf_token"),
    }


@register.filter
def iso_datetime(value):
    """``{{ snapshot.captured_at|iso_datetime }}`` : an ISO 8601 string as a date.

    A timestamp frozen in a JSON snapshot is stored as text. Printed as it is,
    it reads ``2026-11-04T10:44:38.610034+00:00``; this renders it like every
    other date-time of the interface, in the active locale and time zone. A
    value that is not a timestamp is returned unchanged.
    """
    from django.utils import formats, timezone
    from django.utils.dateparse import parse_datetime

    if not isinstance(value, str):
        return value
    try:
        parsed = parse_datetime(value)
    except ValueError:
        parsed = None
    if parsed is None:
        return value
    if timezone.is_aware(parsed):
        parsed = timezone.localtime(parsed)
    return formats.date_format(parsed, "SHORT_DATETIME_FORMAT")


@register.filter
def plain_empty_option(bound_field):
    """``{{ field|plain_empty_option }}`` : the field, its select opening on
    *Choose…* / *None* instead of Django's row of dashes.

    Applied by ``includes/form_field.html``, the one renderer every form goes
    through, so it holds whatever the form inherits from and however late it
    set its choices.
    """
    from core.modal_forms import humanise_empty_choice

    inner = getattr(bound_field, "field", None)
    if inner is not None:
        humanise_empty_choice(inner)
    return bound_field


@register.inclusion_tag("components/subhead.html")
def subhead(label, *, icon=None, count=None):
    """A divider title inside a card: ``{% subhead _("Certified scope") icon="diagram-3" count=n %}``."""
    return {"label": label, "icon": icon, "count": count}


# ───────────────────────── Overview rows ───────────────────────────────────


class OverviewNode(_ComponentNode):
    template_name = "components/overview.html"

    def get_context(self, args, kwargs, body, slots):
        if not body:
            return None
        return {"body_html": mark_safe(body)}


@register.tag(name="overview")
def do_overview(parser, token):
    """The icon-led summary rows at the top of a detail page.

    Usage::

        {% overview %}
          {% ov_row "journal-bookmark" _("Framework") %}<a href="...">{{ framework }}</a>{% endov_row %}
          {% ov_row "award" _("Certification body") %}{{ certificate.issuer }}{% endov_row %}
        {% endoverview %}

    A row whose body renders empty is dropped, so optional facts need no
    surrounding ``{% if %}``.
    """
    args, kwargs, nodelist = _parse_tag(parser, token, "endoverview")
    return OverviewNode(args, kwargs, nodelist)


class OvRowNode(_ComponentNode):
    template_name = "components/ov_row.html"

    def get_context(self, args, kwargs, body, slots):
        if not body:
            return None
        return {
            "icon": args[0] if args else kwargs.get("icon"),
            "label": args[1] if len(args) > 1 else kwargs.get("label"),
            "lead": bool(kwargs.get("lead")),
            "rich": bool(kwargs.get("rich")),
            "body_html": mark_safe(body),
        }


@register.tag(name="ov_row")
def do_ov_row(parser, token):
    """One overview row: ``{% ov_row icon label lead=False rich=False %}value{% endov_row %}``.

    ``label`` is not displayed (the icon stands for it) but names the row
    for assistive technology. ``lead`` enlarges the row (the description);
    ``rich`` styles a rich-text value.
    """
    args, kwargs, nodelist = _parse_tag(parser, token, "endov_row")
    return OvRowNode(args, kwargs, nodelist)


# ───────────────────────── Metadata list ───────────────────────────────────


_META_ITEM = '<div class="meta-list__item'
_META_ITEM_BLANK = "meta-list__item--blank"
_META_LABEL = re.compile(r'<dt class="meta-list__label">(.*?)</dt>', re.DOTALL)


class MetaListNode(_ComponentNode):
    template_name = "components/meta_list.html"

    def get_context(self, args, kwargs, body, slots):
        if not body:
            return None
        cols = kwargs.get("cols")
        # A list with no value at all reads as one line naming what it holds,
        # in place of a grid of dashes : a record created short opens on cards
        # that say what can be filled in, not on a wall of "not set".
        items = body.count(_META_ITEM)
        blank_labels = []
        if items and items == body.count(_META_ITEM_BLANK):
            blank_labels = [mark_safe(label.strip()) for label in _META_LABEL.findall(body)]
        return {
            "body_html": mark_safe(body),
            "cols": cols if cols in (2, 3, "2", "3") else None,
            "blank_labels": blank_labels,
        }


@register.tag(name="meta_list")
def do_meta_list(parser, token):
    """A label / value list (``<dl>``): ``{% meta_list cols=2 %}...{% endmeta_list %}``."""
    args, kwargs, nodelist = _parse_tag(parser, token, "endmeta_list")
    return MetaListNode(args, kwargs, nodelist)


class MetaItemNode(_ComponentNode):
    template_name = "components/meta_item.html"

    def get_context(self, args, kwargs, body, slots):
        label = args[0] if args else kwargs.get("label")
        if self.nodelist is None:
            value = args[1] if len(args) > 1 else kwargs.get("value")
            blank = _is_blank(value)
            html = _dash() if blank else value
        else:
            blank = not body
            html = _dash() if blank else mark_safe(body)
        if kwargs.get("hide_empty") and (self.nodelist is not None and not body):
            return None
        return {"label": label, "value_html": html, "wide": bool(kwargs.get("wide")), "blank": blank}


@register.tag(name="meta_item")
def do_meta_item(parser, token):
    """One label / value pair of a ``meta_list``.

    Two forms::

        {% meta_item _("Start date") plan.start_date %}            {# value inline #}
        {% meta_item _("Owner") %}{% user_badge plan.owner %}{% endmeta_item %}

    An empty value renders the dash. ``wide=True`` spans every column of a
    multi-column list; ``hide_empty=True`` drops an empty block item. When
    every item of the list is empty, the list reads as one line naming them
    ("Not filled in yet : Serial number, Hostname.") in place of the dashes.
    """
    bits = token.split_contents()
    positional = [b for b in bits[1:] if not ("=" in b and not b.startswith(("'", '"', "_(")))]
    end = None if len(positional) >= 2 else "endmeta_item"
    args, kwargs, nodelist = _parse_tag(parser, token, end)
    return MetaItemNode(args, kwargs, nodelist)


@register.inclusion_tag("components/record_card.html", takes_context=True)
def record_card(context, obj):
    """The traceability card closing every detail page.

    Reference, version, author and the creation / last-change dates of a
    ``BaseModel``: the audit metadata, always in the same place and order.
    """
    fields = {f.name for f in obj._meta.get_fields()} if hasattr(obj, "_meta") else set()
    return {
        "obj": obj,
        "request": context.get("request"),
        # A model that is not a BaseModel omits the rows it has no field for,
        # rather than showing a dash that would read "not set".
        "has_version": "version" in fields,
        "has_author": "created_by" in fields,
    }


@register.inclusion_tag("components/completeness_card.html")
def completeness_card(report, *, edit_url=""):
    """``{% completeness_card completeness edit_url=edit_url %}`` : what the record still needs.

    Lists the requirements the record does not meet yet
    (``core.completeness``), the ones its lifecycle waits for first, then the
    advised ones. A line whose requirement names a form section opens the
    dialog of that section. Renders nothing for a complete record, or for a
    model that declares no completeness. The context comes from
    ``core.mixins.CompleteOnRecordMixin``.
    """
    if report is None or report.is_complete:
        return {"shown": False}
    return {
        "shown": True,
        "blocking": report.blocking_missing,
        "advised": report.advised_missing,
        "count": len(report.missing),
        "gate_label": report.gate_label,
        "edit_url": edit_url or "",
    }


@register.inclusion_tag("components/section_edit.html")
def section_edit(url, key, label=None):
    """``{% section_edit edit_url "boundaries" _("Boundaries") %}`` : edit one card.

    The button of a detail-page card that opens the dialog of one section of
    the record's form (``Step(..., key=...)``), instead of walking the whole
    form. ``label`` names the section for a screen reader. Renders nothing
    when ``url`` is empty (the user may not edit the record). Goes in the
    ``actions`` slot of ``{% section_card %}``.
    """
    return {"url": url or "", "key": key, "label": label}


# ───────────────────────── References & tags ───────────────────────────────


@register.inclusion_tag("components/definition_list.html")
def definition_list(entries):
    """A list of terms and what they mean (``<dl>``) : the glossary.

    Usage::

        {% definition_list terms %}

    Each entry is a mapping : ``term`` (the word), ``definition`` (a sentence
    or two), and optionally ``id`` (an anchor), ``lead`` (what follows the
    term on its line, the words of an acronym), ``also`` (the other names it
    is known by) and ``url`` / ``url_label`` (where the thing lives).
    """
    return {"entries": entries}


@register.inclusion_tag("components/ref_link.html")
def ref_link(obj, *, url=None, preview_url=None, label=None, reference=None):
    """A linked element: its reference pill, then its name as a link.

    ``url`` navigates; ``preview_url`` opens the element in the drawer
    instead (HTMX). ``label`` defaults to ``obj.name`` then ``str(obj)``.
    """
    if label is None:
        label = getattr(obj, "name", None) or str(obj)
    if reference is None:
        reference = getattr(obj, "reference", "")
    return {"reference": reference, "label": label, "url": url, "preview_url": preview_url}


_HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def tag_colors(color: str | None) -> tuple[str, str]:
    """Return a safe (background, foreground) pair for a tag colour.

    Only a ``#rgb`` / ``#rrggbb`` value is ever written into a style
    attribute (anything else falls back to the neutral token), and the
    label colour is chosen by relative luminance so a pale tag keeps a
    legible, AA-contrasted label.
    """
    if not color or not _HEX_COLOR.match(color):
        return "var(--surface-subtle)", "var(--text-secondary)"
    hexv = color[1:]
    if len(hexv) == 3:
        hexv = "".join(c * 2 for c in hexv)
    r, g, b = (int(hexv[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def channel(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    lum = 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
    # Contrast against white vs. near-black (#161312); pick the stronger one.
    on_white = 1.05 / (lum + 0.05)
    on_dark = (lum + 0.05) / (0.0067 + 0.05)
    return color, ("#ffffff" if on_white >= on_dark else "#161312")


@register.inclusion_tag("components/colour_badge.html")
def colour_badge(color):
    """A colour typed by an administrator, shown as a badge of that colour :
    ``{% colour_badge level.color %}``.

    Only a ``#rgb`` / ``#rrggbb`` value is written into the style attribute
    (anything else renders the dash), and the label takes the ink that reads
    on it (``core.colors.label_on``) : a white label on a pale green or a
    yellow fell under 2:1.
    """
    from core.colors import label_on

    if not color or not _HEX_COLOR.match(str(color)):
        return {"color": None, "dash_html": _dash()}
    value = str(color)
    if len(value) == 4:
        value = "#" + "".join(c * 2 for c in value[1:])
    return {"color": value, "ink": label_on(value), "dash_html": _dash()}


@register.inclusion_tag("components/tag_list.html")
def tag_list(tags, *, dash=False):
    """The tags of an element as coloured pills: ``{% tag_list obj.tags.all %}``.

    ``dash=True`` renders the dash when there is no tag (use it in a
    ``meta_item``); otherwise an empty list renders nothing.
    """
    items = []
    for tag in tags or []:
        bg, fg = tag_colors(getattr(tag, "color", None))
        items.append({"name": getattr(tag, "name", str(tag)), "bg": bg, "fg": fg})
    return {"items": items, "show_dash": dash and not items, "dash_html": _dash()}


# ───────────────────────── Choice badge ────────────────────────────────────

# Field name -> registry type, so {% choice_badge obj "priority" %} needs no type=.
CHOICE_BADGE_TYPES = {
    "priority": "level",
    "criticality": "level",
    "severity": "level",
    "impact_level": "level",
    "compliance_status": "compliance",
    "treatment_decision": "treatment_decision",
    "threat_zone": "threat_zone",
    "methodology": "methodology",
    "dic_criterion": "dic",
    "finding_type": "finding",
    "effectiveness_verdict": "effectiveness",
    "effectiveness": "effectiveness",
    "tlp": "tlp",
    "notification_decision": "notification_decision",
    "triage_decision": "triage_decision",
}


@register.inclusion_tag("components/badge.html")
def choice_badge(obj, field, *, type=None, icon=None, classes=""):
    """The badge of a choice field, labelled with its display value.

    ``{% choice_badge plan "priority" %}`` reads ``plan.priority`` for the
    tone (through ``BADGE_REGISTRY``) and ``plan.get_priority_display()``
    for the label, so the label is always the translated choice label and
    the colour the registry's, never a per-template ``{% if %}`` chain.
    """
    value = getattr(obj, field, None)
    display = getattr(obj, f"get_{field}_display", None)
    label = display() if callable(display) else value
    if _is_blank(value):
        return {"variant": "", "icon": None, "label": "", "classes": classes, "empty": True, "dash_html": _dash()}
    reg_variant, reg_icon, _reg_label = _resolve_badge(value, type or CHOICE_BADGE_TYPES.get(field))
    return {"variant": reg_variant, "icon": icon if icon is not None else None, "label": label, "classes": classes}


# ───────────────────────── Navigation helpers ──────────────────────────────


@register.simple_tag(takes_context=True)
def back_url(context, default="/"):
    """The page the user came from, for a Cancel / Back link.

    The ``Referer`` only when it points at this host (anything else is
    attacker-controllable and would turn the link into an open redirect),
    else ``default``. Usage: ``<a href="{% back_url list_url %}">``.
    """
    from django.utils.http import url_has_allowed_host_and_scheme

    request = context.get("request")
    if request is None:
        return default
    referer = request.META.get("HTTP_REFERER", "")
    if referer and url_has_allowed_host_and_scheme(
        referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return referer
    return default


@register.filter
def badge_variant(value, type_):
    """The registry tone of a value, e.g. for a KPI tile: ``{{ plan.priority|badge_variant:"level" }}``.

    Returns a ``kpi_tile`` tone (secondary maps to neutral).
    """
    variant = _resolve_badge(value, type_)[0]
    return {"secondary": "neutral", "dark": "neutral"}.get(variant, variant)


@register.filter
def score_tone(pct):
    """The tone of a compliance score, as ``progress_bar scheme="score"`` colours it.

    ``{% kpi_tile _("Compliance") pct suffix="%" tone=pct|score_tone %}``:
    success from 80, warning from 50, danger below, neutral without a value.
    """
    try:
        value = float(pct)
    except (TypeError, ValueError):
        return "neutral"
    return "success" if value >= 80 else "warning" if value >= 50 else "danger"
