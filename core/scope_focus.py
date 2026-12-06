# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The scope a user narrows the interface to, from the sidebar.

A permission says what a user may do, their scopes on which records
(``core/scoping.py``). Within what they reach, a user working on one scope
at a time can *focus* the interface on it : the registers and the counters
of the sidebar then show only what is filed under that scope or one of its
sub-scopes. The focus is a preference of the session, never a boundary :
it narrows what the lists show and widens nothing, a record outside it is
still opened from a link, and the REST API and the MCP tools, which filter
by their own parameters, ignore it.

The selector is offered only to a user who reaches more than one scope.
"""
from django.apps import apps

SESSION_KEY = "cairn_scope_focus"


def reachable_scopes(user):
    """The scopes ``user`` may focus on, in the order of the tree."""
    from core.scoping import scoped_queryset

    Scope = apps.get_model("context", "Scope")
    if not getattr(user, "is_authenticated", False):
        return Scope.objects.none()
    return scoped_queryset(user, Scope.objects.all()).select_related("parent_scope").order_by("name")


def focused_scope(request):
    """The scope ``request``'s session is focused on, or ``None``.

    A focus that names a scope the user no longer reaches (deleted, or taken
    out of their groups) is dropped from the session and reads as none.
    """
    cached = getattr(request, "_cairn_scope_focus", False)
    if cached is not False:
        return cached
    scope = None
    session = getattr(request, "session", None)
    pk = session.get(SESSION_KEY) if session is not None else None
    if pk:
        scope = reachable_scopes(request.user).filter(pk=pk).first()
        if scope is None:
            session.pop(SESSION_KEY, None)
    request._cairn_scope_focus = scope
    return scope


def focus_scope_ids(request):
    """The ids a focused list keeps : the focused scope and its sub-scopes.

    ``None`` when the session is not focused. Sub-scopes the user does not
    reach are left out : the focus never widens what they see.
    """
    scope = focused_scope(request)
    if scope is None:
        return None
    ids = {scope.pk, *(child.pk for child in scope.get_descendants())}
    allowed = request.user.get_allowed_scope_ids()
    if allowed is not None and not request.user.is_superuser:
        ids &= set(allowed)
    return ids


def set_focus(request, scope):
    """Focus ``request``'s session on ``scope`` (``None`` : every scope)."""
    if scope is None:
        request.session.pop(SESSION_KEY, None)
    else:
        request.session[SESSION_KEY] = str(scope.pk)
    request._cairn_scope_focus = scope


def apply_focus(request, qs, explicit=None):
    """``qs`` narrowed to the focused scope, unchanged when there is none."""
    from core.scoping import filter_queryset_by_scopes, resolve_scope_lookup

    if request is None or resolve_scope_lookup(qs.model, explicit) is None:
        return qs
    ids = focus_scope_ids(request)
    if ids is None:
        return qs
    return filter_queryset_by_scopes(qs, ids, explicit)
