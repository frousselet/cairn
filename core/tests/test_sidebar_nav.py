# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Tests for the navigation : the sidebar and the breadcrumbs.

The navigation is declared once (``core.navigation.MENU``). The sidebar is
rendered from it : an icon and a name per module, a button that folds and
unfolds its pages beneath it, one module open at a time. Every group of pages
ships folded and the one holding the current page is opened client-side, so
the sidebar is always derived from the URL : nothing is stored per user, and a
group shipping open would put a second module open at once. The sidebar folds
into a rail of icons.
"""

import re

import pytest
from django.test import Client
from django.urls import reverse

from accounts.tests.factories import GroupFactory, PermissionFactory, UserFactory
from core.navigation import MENU, NAV_TREE, nav_views, required_permissions, visible_menu

pytestmark = pytest.mark.django_db


def _sidebar_html(user=None):
    client = Client()
    client.force_login(user or UserFactory(is_superuser=True))
    html = client.get(reverse("home")).content.decode()
    return html.split('<aside class="sidebar"', 1)[1].split("</aside>", 1)[0]


def _user_with(*codenames):
    user = UserFactory()
    group = GroupFactory()
    for codename in codenames:
        module, feature, action = codename.split(".")
        group.permissions.add(PermissionFactory(
            codename=codename, module=module, feature=feature, action=action,
        ))
    group.users.add(user)
    return user


class TestSidebarStructure:
    def test_each_module_holds_its_pages_one_level_deep(self):
        """A module lists its pages beneath it : no group inside a group."""
        sidebar = _sidebar_html()
        groups = re.findall(
            r'<div class="sidebar-group" id="nav-([a-z]+)" role="group" aria-label="[^"]+" hidden>(.*?)</div>',
            sidebar, re.S,
        )
        assert [key for key, _body in groups] == [section.key for section in MENU]
        for _key, body in groups:
            assert 'class="sidebar-group"' not in body
            assert 'class="sidebar-link sidebar-sub"' in body

    def test_every_group_ships_hidden(self):
        sidebar = _sidebar_html()
        assert sidebar.count('class="sidebar-group"') == len(MENU)
        assert sidebar.count('role="group"') == sidebar.count(" hidden>")
        for section in MENU:
            assert f'aria-controls="nav-{section.key}" aria-expanded="false"' in sidebar, section.key

    def test_each_module_is_a_button_that_folds_its_pages(self):
        """A click on a module unfolds its pages without leaving the page : a button, never a link."""
        menu = visible_menu(UserFactory(is_superuser=True))
        toggles = re.findall(
            r'<div class="sidebar-module" data-section="([a-z]+)" data-counts-url="[^"]+">\s*<button type="button" class="sidebar-module__toggle"'
            r' aria-controls="nav-\1" aria-expanded="false"[^>]*>\s*<i class="bi bi-([a-z0-9-]+)" aria-hidden="true"></i>'
            r'<span class="sidebar-label">([^<]+)</span>',
            _sidebar_html(),
        )
        assert [(key, icon) for key, icon, _label in toggles] == [
            (section["key"], section["icon"]) for section in menu
        ]
        assert all(label.strip() for *_rest, label in toggles)

    def test_reference_data_and_administration_come_last_after_a_separator(self):
        sidebar = _sidebar_html()
        # One separator after the everyday links, one before the set-up modules.
        assert sidebar.count('class="sidebar-sep"') == 2
        tail = sidebar.rsplit('class="sidebar-sep"', 1)[1]
        assert re.findall(r'data-section="([a-z]+)"', tail) == ["reference", "administration"]

    def test_no_section_heading_is_left_above_the_sections(self):
        """The headings were the third level : a section is its own heading now."""
        assert 'class="sidebar-section"' not in _sidebar_html()

    def test_the_everyday_links_stay_outside_the_modules(self):
        nav = _sidebar_html().split('<nav class="sidebar-nav"', 1)[1].split("</nav>", 1)[0]
        everyday = nav.split('class="sidebar-module"', 1)[0]
        modules = nav.split('class="sidebar-module"', 1)[1]
        for url_name in ("home", "calendar", "kanban"):
            assert f'href="{reverse(url_name)}" class="sidebar-link sidebar-everyday"' in everyday
            assert f'href="{reverse(url_name)}"' not in modules

    def test_the_menu_folds_into_a_rail_of_icons(self):
        sidebar = _sidebar_html()
        fold = re.search(r'<button type="button" class="sidebar-fold" id="sidebarFoldBtn"[^>]*>', sidebar).group(0)
        assert 'aria-controls="sidebar"' in fold
        assert 'aria-expanded="true"' in fold
        assert 'aria-label="Fold the menu"' in fold
        assert 'data-label-unfold="Unfold the menu"' in fold

    def test_the_top_bar_of_a_phone_holds_the_search_and_the_menu(self):
        client = Client()
        client.force_login(UserFactory(is_superuser=True))
        html = client.get(reverse("home")).content.decode()
        bar = html.split('<header class="mobile-topbar"', 1)[1].split("</header>", 1)[0]
        assert 'id="bottomSearchBtn"' in bar
        assert 'class="mobile-topbar__btn mobile-menu-toggle" data-on-click="toggleSidebar"' in bar
        assert 'class="bottom-bar' not in html

    def test_no_two_entries_share_a_label(self):
        """"Documents" once named both the contracts and the policies. (A
        section may be named after its main register : Incidents > Incidents.)"""
        labels = [item.label for section in MENU for item in section.items if item.in_menu]
        assert len(labels) == len(set(labels)), sorted(label for label in labels if labels.count(label) > 1)
        sections = [section.label for section in MENU]
        assert len(sections) == len(set(sections))

    def test_reference_data_is_kept_out_of_the_working_sections(self):
        reference = {item.label for section in MENU if section.key == "reference" for item in section.items}
        assert {"Supplier types", "Risk criteria", "Threats", "Requirement mappings"} <= reference
        working = {
            item.label
            for section in MENU if section.key not in ("reference", "administration")
            for item in section.items
        }
        assert not working & reference


class TestSidebarEntries:
    def test_an_entry_with_several_views_is_one_line(self):
        sidebar = _sidebar_html()
        organizational = reverse("context:indicator-organizational-list")
        technical = reverse("context:indicator-technical-list")
        # Its views, then the address of the pages of an indicator (``prefixes``).
        paths = f"{organizational} {technical} /context/indicators/"
        assert f'href="{organizational}" class="sidebar-link sidebar-sub" data-nav-paths="{paths}"' in sidebar
        assert f'href="{technical}" class="sidebar-link' not in sidebar

    def test_an_entry_is_shown_to_those_the_page_lets_in(self):
        """The permission is read from the view : an entry that would only
        lead to a refusal is not offered."""
        assert required_permissions("risks:risk-list") == ("risks.risk.read",)
        outsider = UserFactory()
        reader = _user_with("risks.risk.read")
        assert reverse("risks:risk-list") not in _sidebar_html(outsider)
        sidebar = _sidebar_html(reader)
        assert reverse("risks:risk-list") in sidebar
        assert reverse("risks:assessment-list") not in sidebar

    def test_a_section_with_nothing_to_show_is_left_out(self):
        sections = {section["key"] for section in visible_menu(_user_with("risks.risk.read"))}
        assert sections == {"risks"}

    def test_administration_needs_a_system_permission(self):
        assert "nav-administration" not in _sidebar_html(_user_with("risks.risk.read"))
        assert "nav-administration" in _sidebar_html(_user_with("system.users.read"))

    def test_every_entry_resolves(self):
        for section in MENU:
            for item in section.items:
                # Aliases are detail pages : they need a record to be reversed.
                for name in [item.url_name, *[view.url_name for view in item.views]]:
                    if name:
                        assert reverse(name)


def _current_entry(menu, path):
    """The entry the sidebar marks current on ``path`` : base.html's rule.

    The entry whose URL (one of ``data-nav-paths``) is the longest prefix of
    the path; a URL that does not end with a slash, and "/", match themselves
    only.
    """
    best, current = 0, None
    for section in menu:
        for item in section["items"]:
            for prefix in item["paths"].split():
                if prefix == path or (prefix != "/" and prefix.endswith("/") and path.startswith(prefix)):
                    if len(prefix) > best:
                        best, current = len(prefix), item["label"]
    return current


#: The page addresses of a module that mark no entry on purpose, each with its reason.
_UNMARKED = {
    r"^/(context|assets|compliance|risks)/$": "the root of a module redirects to its first register",
    r"^/trust/": "the public Trust Center, opened without the application shell",
    r"^/documents/acknowledge/": "the reader's own acknowledgements, reached from the user menu and notifications",
}
#: Endpoints that answer a fragment, a file or a redirect : no page to mark.
_NOT_A_PAGE = re.compile(
    r"table-body|partial|toggle|/api/|preview|scale-choices|refresh|history|/delete/|/record/|consolidate"
    r"|json|/pdf/|/download/|/transition/|/export/|/sign/|/dismiss|/filings/$"
)


class TestEveryPageMarksItsEntry:
    def test_every_page_of_a_module_marks_an_entry_of_the_sidebar(self):
        """A form opened as a page under /risks/ebios/ marked nothing : the
        rows of an EBIOS RM study are edited there, outside the Assessments
        entry's address. Entries now claim such addresses (``prefixes``)."""
        from django.urls import URLResolver, get_resolver

        sample = {"uuid": "00000000-0000-0000-0000-000000000000", "int": "1"}
        modules = re.compile(r"^(context|assets|compliance|risks|incidents|documents|controls|reports|trust)")

        def routes(patterns, prefix=""):
            for pattern in patterns:
                route = prefix + str(pattern.pattern)
                if isinstance(pattern, URLResolver):
                    yield from routes(pattern.url_patterns, route)
                else:
                    yield route

        menu = visible_menu(UserFactory(is_superuser=True))
        unmarked = []
        for route in routes(get_resolver().url_patterns):
            if not modules.search(route):
                continue
            path = "/" + re.sub(r"<(?:(\w+):)?\w+>", lambda m: sample.get(m.group(1) or "str", "x"), route)
            if _NOT_A_PAGE.search(path) or any(re.search(rule, path) for rule in _UNMARKED):
                continue
            if _current_entry(menu, path) is None:
                unmarked.append(path)
        assert unmarked == [], "No sidebar entry is current on :\n" + "\n".join(unmarked)

    def test_an_ebios_rm_row_edited_as_a_page_marks_the_assessments(self):
        menu = visible_menu(UserFactory(is_superuser=True))

        assert _current_entry(menu, "/risks/ebios/study-frameworks/00000000-0000-0000-0000-000000000000/edit/") == "Assessments"
        assert _current_entry(menu, "/risks/assessments/") == "Assessments"


class TestBreadcrumbs:
    def test_a_page_reads_section_then_entry(self):
        assert NAV_TREE["context:scope-list"] == ("Governance", None, "Scopes")
        assert NAV_TREE["incidents:incident-detail"] == ("Incidents", None, "Incidents")

    def test_a_view_reads_section_entry_view(self):
        assert NAV_TREE["context:indicator-technical-list"] == ("Governance", "Indicators", "Technical")

    def test_an_entry_outside_the_sidebar_still_has_its_breadcrumb(self):
        assert NAV_TREE["documents:acknowledge-list"] == ("Compliance", None, "To acknowledge")
        assert reverse("documents:acknowledge-list") not in "".join(
            item["paths"] for section in visible_menu(UserFactory(is_superuser=True)) for item in section["items"]
        )


class TestViewSwitcher:
    def test_a_list_of_several_views_shows_the_switcher(self):
        client = Client()
        client.force_login(UserFactory(is_superuser=True))
        html = client.get(reverse("context:indicator-technical-list")).content.decode()
        assert 'class="page-switcher"' in html
        technical = reverse("context:indicator-technical-list")
        assert f'href="{technical}" class="page-switcher__link is-current" aria-current="page"' in html
        assert f'href="{reverse("context:indicator-organizational-list")}" class="page-switcher__link"' in html

    def test_a_plain_list_has_no_switcher(self):
        client = Client()
        client.force_login(UserFactory(is_superuser=True))
        assert 'class="page-switcher"' not in client.get(reverse("context:scope-list")).content.decode()

    def test_the_switcher_only_offers_the_views_the_user_may_open(self):
        superuser = UserFactory(is_superuser=True)
        assert len(nav_views("assets:dependency-list", superuser)) == 5
        # One view left is not a choice : no switcher.
        assert nav_views("assets:dependency-list", UserFactory()) == []
