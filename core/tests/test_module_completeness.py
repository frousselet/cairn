# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Tests for the completeness of each module : widget, REST API and MCP tool."""

import json

import pytest
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.tests.factories import UserFactory
from context.tests.factories import ScopeFactory
from core.module_completeness import module_completeness
from mcp.server import McpServer
from mcp.tools import register_all_tools

pytestmark = pytest.mark.django_db


def _governance(rows):
    return next(row for row in rows if row["key"] == "governance")


class TestModuleCompleteness:
    def test_a_module_counts_its_records_and_what_blocks_them(self):
        ScopeFactory(name="Group", description="")
        rows = module_completeness(UserFactory(is_superuser=True))
        governance = _governance(rows)
        assert governance["total"] >= 1
        assert 0 <= governance["complete"] <= governance["total"]
        assert governance["percent"] == round(governance["complete"] * 100 / governance["total"])
        assert len(governance["actions"]) <= 5
        for action in governance["actions"]:
            assert action["record"] and action["action"]

    def test_the_least_complete_module_comes_first(self):
        ScopeFactory()
        rows = module_completeness(UserFactory(is_superuser=True))
        assert [row["percent"] for row in rows] == sorted(row["percent"] for row in rows)

    def test_reference_data_and_administration_are_left_out(self):
        ScopeFactory()
        keys = {row["key"] for row in module_completeness(UserFactory(is_superuser=True))}
        assert not keys & {"reference", "administration"}

    def test_a_user_sees_only_the_modules_they_may_open(self):
        ScopeFactory()
        assert module_completeness(UserFactory()) == []

    def test_an_archived_record_is_left_out(self):
        scope = ScopeFactory()
        user = UserFactory(is_superuser=True)
        before = _governance(module_completeness(user))["total"]
        type(scope).objects.filter(pk=scope.pk).update(workflow_state="archived")
        rows = module_completeness(user)
        after = next((row["total"] for row in rows if row["key"] == "governance"), 0)
        assert after == before - 1


class TestSurfaces:
    def test_the_widget_loads_its_rows(self):
        ScopeFactory()
        client = Client()
        client.force_login(UserFactory(is_superuser=True))
        html = client.get(reverse("dashboard-module-completeness")).content.decode()
        assert 'class="module-completeness__list"' in html
        assert 'role="img"' in html

    def test_the_widget_says_when_there_is_nothing_to_complete(self):
        client = Client()
        client.force_login(UserFactory())
        html = client.get(reverse("dashboard-module-completeness")).content.decode()
        assert "No record to complete yet." in html

    def test_the_rest_api_gives_the_same_figures(self):
        ScopeFactory()
        user = UserFactory(is_superuser=True)
        api = APIClient()
        api.force_authenticate(user)
        response = api.get("/api/v1/dashboard/module-completeness/")
        assert response.status_code == 200
        assert response.json()["data"]["modules"] == json.loads(json.dumps(module_completeness(user)))

    def test_the_rest_api_needs_a_session(self):
        assert APIClient().get("/api/v1/dashboard/module-completeness/").status_code in (401, 403)

    def test_the_mcp_tool_gives_the_same_figures(self):
        ScopeFactory()
        user = UserFactory(is_superuser=True)
        server = McpServer()
        register_all_tools(server)
        result = server.handle_request(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "get_module_completeness", "arguments": {}},
        }), user)
        data = json.loads(result["result"]["content"][0]["text"])
        assert data["modules"] == json.loads(json.dumps(module_completeness(user)))
