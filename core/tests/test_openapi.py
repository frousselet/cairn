# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The OpenAPI schema of the REST API (``core/openapi.py``) and its viewer.

The schema is held to three things : it is generated without a single warning
or error (an endpoint drf-spectacular cannot read is an endpoint documented
wrong), it validates against the OpenAPI 3 specification, and it covers every
route of ``/api/v1/``. Answers of the running API are then checked against it,
so the envelope it documents is the one the renderer sends.
"""

import copy
import re

import pytest
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver, reverse
from drf_spectacular.drainage import GENERATOR_STATS
from drf_spectacular.validation import validate_schema
from jsonschema import Draft4Validator
from rest_framework.views import APIView

from accounts.tests.factories import UserFactory
from core import openapi

pytestmark = pytest.mark.django_db


@pytest.fixture(scope="module")
def schema(django_db_blocker):
    with django_db_blocker.unblock():
        openapi._generated.cache_clear()
        GENERATOR_STATS.reset()
        generated = openapi.generated_schema("en")
        problems = (set(GENERATOR_STATS._warn_cache), set(GENERATOR_STATS._error_cache))
    return generated, problems


@pytest.fixture
def signed_in():
    client = Client()
    client.force_login(UserFactory(is_superuser=True))
    return client


def _routes(resolver=None, prefix=""):
    """``(path, view class)`` of every DRF route of the URL configuration."""
    resolver = resolver or get_resolver()
    for entry in resolver.url_patterns:
        if isinstance(entry, URLResolver):
            yield from _routes(entry, prefix + str(entry.pattern))
        elif isinstance(entry, URLPattern):
            view = getattr(entry.callback, "cls", None)
            if view is not None and issubclass(view, APIView):
                yield prefix + str(entry.pattern), view


def _normalised(path):
    """A route with its parameters blanked, comparable with a schema path."""
    path = path.replace("^", "").replace("$", "")
    path = re.sub(r"\(\?P<\w+>[^)]*\)", "{}", path)
    path = re.sub(r"<(?:\w+:)?\w+>", "{}", path)
    path = re.sub(r"\{\w+\}", "{}", path)
    return "/" + path.lstrip("/")


def _json_schema(node):
    """An OpenAPI 3.0 schema as JSON Schema : ``nullable`` becomes a ``null`` type."""
    if isinstance(node, list):
        return [_json_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    node = {key: _json_schema(value) for key, value in node.items()}
    if node.pop("nullable", False):
        if "type" in node:
            node["type"] = [node["type"], "null"]
            if "enum" in node:
                node["enum"] = [*node["enum"], None]
        else:
            node = {"anyOf": [node, {"type": "null"}]}
    return node


def _check(schema, path, method, response, code="200"):
    """Fail unless ``response`` (to ``method path``) matches its schema; ``schema`` is
    the document, or the ``(document, problems)`` pair of the fixture."""
    document = schema[0] if isinstance(schema, tuple) else schema
    answer = document["paths"][path][method]["responses"][code]["content"]["application/json"]["schema"]
    validator_schema = _json_schema({**copy.deepcopy(answer), "components": document["components"]})
    errors = sorted(Draft4Validator(validator_schema).iter_errors(response.json()), key=str)
    assert not errors, f"{method.upper()} {path} does not answer what the schema says : " + "; ".join(
        f"{'/'.join(str(part) for part in error.absolute_path)} : {error.message}" for error in errors
    )


class TestTheSchema:
    def test_it_is_generated_without_a_warning_or_an_error(self, schema):
        _document, (warnings, errors) = schema
        assert not errors, "\n".join(sorted(errors))
        assert not warnings, "\n".join(sorted(warnings))

    def test_it_validates_against_the_openapi_specification(self, schema):
        document, _problems = schema
        validate_schema(document)
        assert document["openapi"].startswith("3.")

    def test_it_covers_every_route_of_the_api(self, schema):
        document, _problems = schema
        documented = {_normalised(path) for path in document["paths"]}
        expected = {
            _normalised(path) for path, view in _routes()
            if path.startswith("api/v1/") and "(?P<format>" not in path and "<drf_format_suffix" not in path
            and view.__name__ not in ("SchemaView", "APIRootView")
        }
        missing = sorted(expected - documented)
        assert not missing, "routes of /api/v1/ missing from the schema :\n  " + "\n  ".join(missing)
        assert len(documented) > 400

    def test_every_way_to_authenticate_is_declared(self, schema):
        document, _problems = schema
        assert set(document["components"]["securitySchemes"]) == {"cookieAuth", "jwtAuth", "oauthToken"}

    def test_choice_sets_are_named_after_their_class(self, schema):
        document, _problems = schema
        names = set(document["components"]["schemas"])
        assert "AccessEventTypeEnum" in names
        assert not [name for name in names if re.search(r"[0-9a-f]{3}Enum$", name)]


class TestTheEnvelope:
    def test_a_page_of_a_list(self, schema, signed_in):
        from context.tests.factories import ScopeFactory

        ScopeFactory()
        _check(schema, "/api/v1/context/scopes/", "get", signed_in.get("/api/v1/context/scopes/"))

    def test_a_record(self, schema, signed_in):
        from context.tests.factories import ScopeFactory

        scope = ScopeFactory()
        _check(schema, "/api/v1/context/scopes/{id}/", "get", signed_in.get(f"/api/v1/context/scopes/{scope.pk}/"))

    def test_a_record_with_a_status_field_is_sent_as_it_is(self, schema, signed_in):
        from incidents.tests.factories import IncidentFactory

        incident = IncidentFactory()
        response = signed_in.get(f"/api/v1/incidents/incidents/{incident.pk}/")
        assert "data" not in response.json()
        _check(schema, "/api/v1/incidents/incidents/{id}/", "get", response)

    def test_a_view_that_writes_its_own_envelope(self, schema, signed_in):
        _check(schema, "/api/v1/auth/me/", "get", signed_in.get("/api/v1/auth/me/"))
        _check(schema, "/api/v1/dependencies/", "get", signed_in.get("/api/v1/dependencies/"))


class TestServing:
    def test_the_schema_is_served_to_a_signed_in_person_only(self, client, signed_in):
        assert client.get(reverse("api-schema")).status_code in (401, 403)
        response = signed_in.get(reverse("api-schema") + "?format=json")
        assert response.status_code == 200
        assert response.json()["openapi"].startswith("3.")
        assert "cairn-openapi.json" in response["Content-Disposition"]

    def test_the_schema_is_served_in_yaml_by_default(self, signed_in):
        response = signed_in.get(reverse("api-schema"))
        assert response.status_code == 200
        assert response.content.startswith(b"openapi: 3.")

    def test_the_viewer_asks_to_sign_in(self, client):
        response = client.get(reverse("api-docs"))
        assert response.status_code == 302
        assert "/accounts/login/" in response["Location"]

    def test_the_viewer_loads_the_instance_s_own_files_only(self, signed_in):
        response = signed_in.get(reverse("api-docs"))
        assert response.status_code == 200
        html = response.content.decode()
        assert "vendor/swagger-ui/swagger-ui-bundle.js" in html
        assert "js/cairn/api-docs.js" in html
        assert not re.search(r"""(?:src|href)=["']https?://""", html)
        policy = response["Content-Security-Policy"]
        assert "script-src 'self'" in policy and "unsafe-eval" not in policy

    def test_the_viewer_sends_nothing_to_the_online_validator(self):
        from django.conf import settings

        script = (settings.BASE_DIR / "static" / "js" / "cairn" / "api-docs.js").read_text()
        assert "validatorUrl: null" in script


class TestTheMcpTool:
    """``describe_rest_api`` : the schema, read by an MCP client."""

    def _call(self, arguments):
        import json

        from mcp.server import McpServer
        from mcp.tools import register_all_tools

        server = McpServer()
        register_all_tools(server)
        result = server.handle_request(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "describe_rest_api", "arguments": arguments},
        }), UserFactory())
        return json.loads(result["result"]["content"][0]["text"])

    def test_it_lists_the_operations_of_a_path(self, schema):
        data = self._call({"path_prefix": "/api/v1/context/scopes/", "method": "get"})
        assert data["count"] == len(data["operations"]) and not data["truncated"]
        assert {"context_scopes_list", "context_scopes_retrieve"} <= {op["operation_id"] for op in data["operations"]}
        assert {op["method"] for op in data["operations"]} == {"GET"}
        assert data["schema_url"] == "/api/v1/schema/"

    def test_it_describes_an_operation_with_its_components(self, schema):
        data = self._call({"operation_id": "context_scopes_retrieve"})
        assert data["method"] == "GET" and data["path"] == "/api/v1/context/scopes/{id}/"
        assert "Scope" in data["components"]
        answer = data["operation"]["responses"]["200"]["content"]["application/json"]["schema"]
        assert answer["properties"]["status"] == openapi.SUCCESS

    def test_an_unknown_operation_is_an_error(self, schema):
        assert "error" in self._call({"operation_id": "no_such_operation"})
