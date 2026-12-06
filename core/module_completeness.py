# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""How complete each module is : the records that hold everything they need.

A model says what *complete* means for one of its records (``COMPLETENESS``,
``core/completeness.py``). This module adds the records up per module of the
sidebar, for one user : the registers of the module they may open, the
records of those registers they may reach (scopes), archived ones left out.
For each module it gives the number of complete records out of all of them,
the number of records held back by a blocking requirement, and the first of
those blocking actions, each with the record it concerns.

The dashboard's *Completeness by module* widget, the REST API
(``GET /api/v1/dashboard/module-completeness/``) and the MCP tool
``get_module_completeness`` all read :func:`module_completeness`.
"""

from __future__ import annotations

from django.urls import Resolver404, resolve

# The modules of the sidebar whose registers hold records with a completeness.
# Reference data and administration are set up once : they are left out.
EXCLUDED_SECTIONS = ("reference", "administration")

# Blocking actions listed per module : the first ones, the rest is counted.
ACTIONS_PER_MODULE = 5


def _registers(section):
    """The models listed by the entries of a sidebar section, in menu order."""
    models = []
    for item in section["items"]:
        for url in item["paths"].split():
            try:
                match = resolve(url)
            except Resolver404:
                continue
            view = getattr(match.func, "view_class", None)
            model = getattr(view, "model", None)
            if model is None:
                queryset = getattr(view, "queryset", None)
                model = getattr(queryset, "model", None)
            if model is not None and getattr(model, "COMPLETENESS", None) is not None and model not in models:
                models.append(model)
    return models


def _label(obj):
    reference = getattr(obj, "reference", "") or ""
    name = str(obj)
    if reference and not name.startswith(reference):
        return f"{reference} : {name}"
    return name


def _url(obj):
    try:
        return obj.get_absolute_url()
    except Exception:
        return ""


def module_completeness(user, *, actions=ACTIONS_PER_MODULE):
    """The completeness of each module ``user`` may open, least complete first.

    Returns ``[{"key", "label", "icon", "complete", "total", "percent",
    "blocking", "actions": [{"record", "url", "action"}]}]``. A module with no
    record to complete is left out. ``percent`` is the share of complete
    records, rounded; ``blocking`` counts the records a blocking requirement
    holds back; ``actions`` lists the first blocking requirements, each with
    the record it concerns and the address of that record.
    """
    from django.utils.translation import gettext

    from core.completeness import completeness_of
    from core.navigation import visible_menu
    from core.scoping import scoped_queryset

    rows = []
    for section in visible_menu(user):
        if section["key"] in EXCLUDED_SECTIONS:
            continue
        complete = total = blocking = 0
        pending = []
        for model in _registers(section):
            queryset = scoped_queryset(user, model.objects.all())
            if any(field.name == "workflow_state" for field in model._meta.get_fields()):
                queryset = queryset.exclude(workflow_state="archived")
            for obj in queryset:
                report = completeness_of(obj)
                if report is None or not report.items:
                    continue
                total += 1
                if report.is_complete:
                    complete += 1
                missing = report.blocking_missing
                if missing:
                    blocking += 1
                    if len(pending) < actions:
                        pending.append({
                            "record": _label(obj),
                            "url": _url(obj),
                            "action": missing[0].label,
                        })
        if not total:
            continue
        rows.append({
            "key": section["key"],
            "label": gettext(section["label"]) if isinstance(section["label"], str) else str(section["label"]),
            "icon": section["icon"],
            "complete": complete,
            "total": total,
            "percent": round(complete * 100 / total),
            "blocking": blocking,
            "actions": pending,
        })
    rows.sort(key=lambda row: (row["percent"], -row["blocking"], row["label"]))
    return rows
