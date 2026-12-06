# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The scope selector and the counters of the sidebar.

A user who reaches more than one scope can focus the interface on one of
them : the registers then list what is filed under it or its sub-scopes, and
the counters beside the pages of a module count the same rows. The focus
narrows, never widens : a scope out of reach cannot be chosen.
"""

import pytest
from django.test import Client
from django.urls import reverse

from accounts.tests.factories import GroupFactory, PermissionFactory, UserFactory
from context.tests.factories import IssueFactory, ScopeFactory
from core.navigation import MENU, section_counts
from core.scope_focus import SESSION_KEY

pytestmark = pytest.mark.django_db


def _client(user):
    client = Client()
    client.force_login(user)
    return client


def _restricted_user(*scopes, codenames=("context.issue.read", "context.scope.read")):
    user = UserFactory()
    group = GroupFactory()
    for codename in codenames:
        module, feature, action = codename.split(".")
        group.permissions.add(PermissionFactory(codename=codename, module=module, feature=feature, action=action))
    group.allowed_scopes.add(*scopes)
    group.users.add(user)
    return user


def _sidebar(client):
    html = client.get(reverse("home")).content.decode()
    return html.split('<aside class="sidebar"', 1)[1].split("</aside>", 1)[0]


class TestSelector:
    def test_offered_to_a_user_who_reaches_several_scopes(self):
        north, south = ScopeFactory(name="North"), ScopeFactory(name="South")
        sidebar = _sidebar(_client(_restricted_user(north, south)))
        assert 'class="sidebar-scope dropdown"' in sidebar
        assert "North" in sidebar and "South" in sidebar

    def test_not_offered_to_a_user_who_reaches_one_scope(self):
        north = ScopeFactory(name="North")
        ScopeFactory(name="South")
        sidebar = _sidebar(_client(_restricted_user(north)))
        assert "sidebar-scope" not in sidebar

    def test_lists_only_the_scopes_the_user_reaches(self):
        north, south = ScopeFactory(name="North"), ScopeFactory(name="South")
        ScopeFactory(name="Hidden West")
        sidebar = _sidebar(_client(_restricted_user(north, south)))
        assert "Hidden West" not in sidebar

    def test_a_scope_out_of_reach_cannot_be_chosen(self):
        north, south = ScopeFactory(), ScopeFactory()
        west = ScopeFactory()
        client = _client(_restricted_user(north, south))
        response = client.post(reverse("scope-focus"), {"scope": str(west.pk), "next": "/"})
        assert response.status_code == 404
        assert SESSION_KEY not in client.session

    def test_a_malformed_scope_answers_not_found(self):
        client = _client(UserFactory(is_superuser=True))
        response = client.post(reverse("scope-focus"), {"scope": "not-a-uuid", "next": "/"})
        assert response.status_code == 404

    def test_returns_to_the_page_and_never_off_site(self):
        north, south = ScopeFactory(), ScopeFactory()
        client = _client(_restricted_user(north, south))
        response = client.post(reverse("scope-focus"), {"scope": str(north.pk), "next": "/context/issues/?q=x"})
        assert response.status_code == 302 and response["Location"] == "/context/issues/?q=x"
        response = client.post(reverse("scope-focus"), {"scope": "", "next": "https://evil.example/"})
        assert response["Location"] == reverse("home")
        assert SESSION_KEY not in client.session

    def test_the_focused_scope_is_named_in_the_sidebar(self):
        north, south = ScopeFactory(name="North"), ScopeFactory(name="South")
        client = _client(_restricted_user(north, south))
        client.post(reverse("scope-focus"), {"scope": str(south.pk), "next": "/"})
        sidebar = _sidebar(client)
        assert '<span class="sidebar-scope__name">South</span>' in sidebar

    def test_a_focus_on_a_scope_taken_away_is_dropped(self):
        north, south = ScopeFactory(), ScopeFactory()
        user = _restricted_user(north, south)
        client = _client(user)
        client.post(reverse("scope-focus"), {"scope": str(south.pk), "next": "/"})
        from accounts.models import Group

        Group.objects.get(users=user).allowed_scopes.remove(south)
        assert client.get(reverse("context:issue-list")).status_code == 200
        assert SESSION_KEY not in client.session


class TestFocusNarrowsTheRegisters:
    def test_a_list_shows_only_the_focused_scope_and_its_sub_scopes(self):
        group = ScopeFactory(name="Group")
        subsidiary = ScopeFactory(name="Subsidiary", parent_scope=group)
        other = ScopeFactory(name="Other")
        IssueFactory(name="Issue of the group", scope=group)
        IssueFactory(name="Issue of the subsidiary", scope=subsidiary)
        IssueFactory(name="Issue elsewhere", scope=other)
        client = _client(UserFactory(is_superuser=True))
        client.post(reverse("scope-focus"), {"scope": str(group.pk), "next": "/"})
        html = client.get(reverse("context:issue-list")).content.decode()
        assert "Issue of the group" in html and "Issue of the subsidiary" in html
        assert "Issue elsewhere" not in html

    def test_a_record_out_of_the_focus_still_opens(self):
        north, south = ScopeFactory(), ScopeFactory()
        issue = IssueFactory(scope=south)
        client = _client(UserFactory(is_superuser=True))
        client.post(reverse("scope-focus"), {"scope": str(north.pk), "next": "/"})
        assert client.get(reverse("context:issue-detail", args=[issue.pk])).status_code == 200

    def test_back_to_every_scope(self):
        north, south = ScopeFactory(), ScopeFactory()
        IssueFactory(name="Issue of the south", scope=south)
        client = _client(UserFactory(is_superuser=True))
        client.post(reverse("scope-focus"), {"scope": str(north.pk), "next": "/"})
        client.post(reverse("scope-focus"), {"scope": "", "next": "/"})
        assert "Issue of the south" in client.get(reverse("context:issue-list")).content.decode()


class TestCounters:
    def test_every_module_points_at_its_counters(self):
        sidebar = _sidebar(_client(UserFactory(is_superuser=True)))
        for section in MENU:
            assert f'data-counts-url="{reverse("nav-counts", args=[section.key])}"' in sidebar

    def test_every_register_of_the_menu_is_counted(self, caplog):
        """Each single-page entry whose page is a register gets a number."""
        client = _client(UserFactory(is_superuser=True))
        for section in MENU:
            response = client.get(reverse("nav-counts", args=[section.key]))
            assert response.status_code == 200
            counts = response.json()["counts"]
            assert all(isinstance(n, int) for n in counts.values())
        governance = client.get(reverse("nav-counts", args=["governance"])).json()["counts"]
        assert reverse("context:issue-list") in governance
        assert not [r for r in caplog.records if r.levelname == "ERROR"]

    def test_counts_respect_tenancy_and_focus(self, rf):
        north, south, west = ScopeFactory(), ScopeFactory(), ScopeFactory()
        IssueFactory(scope=north)
        IssueFactory(scope=south)
        IssueFactory(scope=west)
        client = _client(_restricted_user(north, south))
        issues = reverse("context:issue-list")
        assert client.get(reverse("nav-counts", args=["governance"])).json()["counts"][issues] == 2
        client.post(reverse("scope-focus"), {"scope": str(south.pk), "next": "/"})
        assert client.get(reverse("nav-counts", args=["governance"])).json()["counts"][issues] == 1

    def test_a_page_the_user_may_not_open_is_not_counted(self):
        north = ScopeFactory()
        client = _client(_restricted_user(north))
        counts = client.get(reverse("nav-counts", args=["risks"])).json()["counts"]
        assert counts == {}

    def test_an_unknown_module_has_no_counters(self, rf):
        request = rf.get("/")
        request.user = UserFactory(is_superuser=True)
        request.session = {}
        assert section_counts(request, "nowhere") == {}

    def test_a_visitor_is_sent_to_sign_in(self):
        response = Client().get(reverse("nav-counts", args=["governance"]))
        assert response.status_code == 302
