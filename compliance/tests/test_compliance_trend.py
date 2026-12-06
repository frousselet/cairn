# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The 30-day trend of the overall compliance.

The trend is drawn from daily snapshots of each framework's compliance,
never from a value guessed for a day that has none. The dashboard, the REST
endpoint and the MCP tool read the same series, within the reader's scopes.
"""
import json
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.tests.factories import GroupFactory, PermissionFactory, UserFactory
from compliance.models import FrameworkComplianceSnapshot
from compliance.services import overall_compliance_trend, record_todays_snapshots_once, trend_summary
from compliance.tests.factories import FrameworkFactory
from context.tests.factories import ScopeFactory

pytestmark = pytest.mark.django_db


def _active(**kwargs):
    return FrameworkFactory(status="active", workflow_state="validated", **kwargs)


def _snap(framework, days_ago, value):
    return FrameworkComplianceSnapshot.objects.create(
        framework=framework, day=timezone.localdate() - timedelta(days=days_ago), compliance=value,
    )


def _reader(*scopes):
    user = UserFactory()
    group = GroupFactory()
    group.permissions.add(PermissionFactory(
        codename="compliance.framework.read", module="compliance", feature="framework", action="read",
    ))
    group.allowed_scopes.add(*scopes)
    group.users.add(user)
    return user


class TestSeries:
    def test_a_day_is_the_average_of_the_frameworks_recorded_that_day(self):
        a, b = _active(), _active()
        _snap(a, 3, 40)
        _snap(b, 3, 60)
        _snap(a, 1, 50)
        points = overall_compliance_trend([a, b])
        assert [(p["value"], p["frameworks"]) for p in points] == [(50, 2), (50, 1)]

    def test_a_day_without_snapshot_has_no_point(self):
        a = _active()
        _snap(a, 10, 30)
        _snap(a, 2, 45)
        points = overall_compliance_trend([a])
        assert len(points) == 2

    def test_the_window_is_thirty_days(self):
        a = _active()
        _snap(a, 30, 10)
        _snap(a, 29, 20)
        _snap(a, 0, 30)
        assert [p["value"] for p in overall_compliance_trend([a])] == [20, 30]

    def test_a_summary_needs_two_points(self):
        a = _active()
        _snap(a, 0, 30)
        assert trend_summary(overall_compliance_trend([a])) is None
        _snap(a, 5, 40)
        summary = trend_summary(overall_compliance_trend([a]))
        assert summary["delta"] == -10 and summary["change"] == 10

    def test_today_is_recorded_once(self):
        a = _active()
        a.computed_compliance, a.req_count = 42, 7
        assert record_todays_snapshots_once([a]) == 1
        a.computed_compliance = 80
        assert record_todays_snapshots_once([a]) == 0
        assert FrameworkComplianceSnapshot.objects.get(framework=a).compliance == 42

    def test_the_daily_command_records_every_active_framework_and_replaces_the_day(self):
        a = _active()
        FrameworkFactory()  # a draft does not count
        _snap(a, 0, 99)
        call_command("compliance_snapshot", stdout=open("/dev/null", "w"))
        assert FrameworkComplianceSnapshot.objects.count() == 1
        assert FrameworkComplianceSnapshot.objects.get(framework=a).compliance == 0

    def test_the_dry_run_records_nothing(self):
        _active()
        call_command("compliance_snapshot", "--dry-run", stdout=open("/dev/null", "w"))
        assert not FrameworkComplianceSnapshot.objects.exists()


class TestSurfaces:
    def test_the_dashboard_shows_the_movement(self):
        a = _active()
        _snap(a, 12, 20)
        client = Client()
        client.force_login(UserFactory(is_superuser=True))
        html = client.get(reverse("home")).content.decode()
        # Today's value (0 : no requirement) is recorded by the dashboard itself.
        assert "Down 20 points since" in html
        assert 'data-sparkline="20,0"' in html

    def test_rest_and_mcp_return_the_same_series_within_the_scopes(self):
        north, south = ScopeFactory(), ScopeFactory()
        mine, other = _active(), _active()
        mine.scopes.add(north)
        other.scopes.add(south)
        _snap(mine, 4, 30)
        _snap(mine, 1, 35)
        _snap(other, 4, 90)
        user = _reader(north)

        api = APIClient()
        api.force_authenticate(user)
        response = api.get("/api/v1/compliance/frameworks/overall-trend/")
        rest = response.json()["data"]
        assert [p["value"] for p in rest["points"]] == [30, 35]

        from mcp.server import McpServer
        from mcp.tools import register_all_tools

        server = McpServer()
        register_all_tools(server)
        result = server.handle_request(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "get_overall_compliance_trend", "arguments": {}},
        }), user)
        tool = json.loads(result["result"]["content"][0]["text"])
        assert tool == rest

    def test_rest_refuses_a_malformed_window(self):
        api = APIClient()
        api.force_authenticate(UserFactory(is_superuser=True))
        assert api.get("/api/v1/compliance/frameworks/overall-trend/?days=x").status_code == 400
