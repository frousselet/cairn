# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Single sign-on with OpenID Connect, against an identity provider played by the test.

The issuer answers through an ``httpx.MockTransport`` : its configuration, its
keys, its token endpoint and its user information endpoint. Nothing reaches
the network.
"""

import base64
import hashlib
import json
import time
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from django.urls import reverse

from accounts.constants import AccessEventType
from accounts.models import AccessLog, Group, SingleSignOnRequest, User
from accounts.sso import oidc, pending
from accounts.tests.factories import GroupFactory, UserFactory

pytestmark = pytest.mark.django_db

ISSUER = "https://idp.example.com/realms/acme"
CLIENT_ID = "cairn"
SECRET = "s3cret:with/odd chars"
AUTHORIZE = f"{ISSUER}/protocol/openid-connect/auth"
TOKEN = f"{ISSUER}/protocol/openid-connect/token"
JWKS = f"{ISSUER}/protocol/openid-connect/certs"
USERINFO = f"{ISSUER}/protocol/openid-connect/userinfo"


class Issuer:
    """The identity provider : signs what the test asks, records what it is sent."""

    def __init__(self):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        self.jwks = {"keys": [{**jwk, "kid": "k1", "use": "sig", "alg": "RS256"}]}
        self.configuration = {
            "issuer": ISSUER, "authorization_endpoint": AUTHORIZE, "token_endpoint": TOKEN,
            "jwks_uri": JWKS, "userinfo_endpoint": USERINFO,
        }
        self.claims = {"sub": "a1b2c3", "email": "ada@acme.example", "email_verified": True,
                       "given_name": "Ada", "family_name": "Lovelace", "groups": ["grc-auditors"]}
        self.userinfo = {}
        self.requests = []
        self.nonce = None
        self.token_status = 200
        self.headers = {"kid": "k1"}
        self.algorithm = "RS256"
        self.signing_key = self.key
        self.overrides = {}
        self.authorization_code = "code-123"
        self.expected_verifier = None

    def id_token(self):
        now = int(time.time())
        claims = {"iss": ISSUER, "aud": CLIENT_ID, "iat": now, "exp": now + 300, "nonce": self.nonce,
                  **self.claims, **self.overrides}
        claims = {key: value for key, value in claims.items() if value is not None}
        return jwt.encode(claims, self.signing_key, algorithm=self.algorithm, headers=self.headers)

    def __call__(self, request):
        self.requests.append(request)
        url = str(request.url)
        if url == f"{ISSUER}/.well-known/openid-configuration":
            return httpx.Response(200, json=self.configuration)
        if url == JWKS:
            return httpx.Response(200, json=self.jwks)
        if url == TOKEN:
            form = parse_qs(request.content.decode())
            verifier = form["code_verifier"][0]
            if form["code"][0] != self.authorization_code or verifier != self.expected_verifier:
                return httpx.Response(400, json={"error": "invalid_grant"})
            if self.token_status != 200:
                return httpx.Response(self.token_status, json={"error": "invalid_client"})
            return httpx.Response(200, json={"id_token": self.id_token(), "access_token": "at-1", "token_type": "Bearer"})
        if url == USERINFO:
            return httpx.Response(200, json=self.userinfo)
        return httpx.Response(404)


@pytest.fixture
def issuer(settings, monkeypatch):
    settings.SSO_OIDC_ISSUER = ISSUER
    settings.SSO_OIDC_CLIENT_ID = CLIENT_ID
    settings.SSO_OIDC_CLIENT_SECRET = SECRET
    settings.SSO_CREATE_USERS = True
    settings.SITE_URL = ""
    idp = Issuer()
    monkeypatch.setattr(oidc, "transport", httpx.MockTransport(idp))
    oidc.clear_cache()
    yield idp
    oidc.clear_cache()


def _leave(client, next_url=""):
    response = client.get(reverse("accounts:sso-oidc-login"), {"next": next_url} if next_url else {})
    assert response.status_code == 302
    return response, parse_qs(urlparse(response["Location"]).query)


def _come_back(client, idp, params, **extra):
    row = SingleSignOnRequest.objects.get(key=params["state"][0])
    idp.nonce = row.nonce
    idp.expected_verifier = row.code_verifier
    query = {"code": idp.authorization_code, "state": params["state"][0], **extra}
    return client.get(reverse("accounts:sso-oidc-callback"), query)


def _sign_in(client, idp, next_url=""):
    _, params = _leave(client, next_url)
    return _come_back(client, idp, params)


class TestLeaving:
    def test_the_browser_goes_to_the_issuer_with_state_nonce_and_pkce(self, client, issuer):
        response, params = _leave(client)
        assert response["Location"].startswith(AUTHORIZE + "?")
        assert params["response_type"] == ["code"]
        assert params["client_id"] == [CLIENT_ID]
        assert params["redirect_uri"] == ["http://testserver/accounts/sso/oidc/callback/"]
        assert params["scope"] == ["openid email profile"]
        assert params["code_challenge_method"] == ["S256"]
        row = SingleSignOnRequest.objects.get(key=params["state"][0])
        assert params["nonce"] == [row.nonce]
        digest = hashlib.sha256(row.code_verifier.encode()).digest()
        assert params["code_challenge"] == [base64.urlsafe_b64encode(digest).rstrip(b"=").decode()]
        # The verifier never leaves the server.
        assert row.code_verifier not in response["Location"]
        cookie = response.cookies[pending.COOKIE_NAME]
        assert cookie["httponly"] and cookie["path"] == pending.COOKIE_PATH
        assert cookie["samesite"] == "Lax"

    def test_an_unreachable_issuer_lands_on_the_sign_in_page(self, client, issuer, monkeypatch):
        monkeypatch.setattr(oidc, "transport", httpx.MockTransport(lambda request: httpx.Response(503)))
        response = client.get(reverse("accounts:sso-oidc-login"))
        assert response.status_code == 302 and response["Location"] == reverse("accounts:login")
        assert AccessLog.objects.filter(event_type=AccessEventType.SSO_LOGIN_FAILED).exists()

    def test_a_configuration_naming_another_issuer_is_refused(self, client, issuer):
        issuer.configuration["issuer"] = "https://evil.example.com"
        response = client.get(reverse("accounts:sso-oidc-login"))
        assert response["Location"] == reverse("accounts:login")

    def test_an_endpoint_in_clear_is_refused(self, client, issuer):
        issuer.configuration["token_endpoint"] = "http://idp.example.com/token"
        response = client.get(reverse("accounts:sso-oidc-login"))
        assert response["Location"] == reverse("accounts:login")


class TestProvisioning:
    def test_a_first_sign_in_creates_the_account_and_maps_the_groups(self, client, issuer):
        auditors = GroupFactory(name="Auditors", identity_provider_groups=["grc-auditors"])
        response = _sign_in(client, issuer, next_url="/risks/")
        assert response.status_code == 302 and response["Location"] == "/risks/"
        user = User.objects.get(email="ada@acme.example")
        assert (user.first_name, user.last_name) == ("Ada", "Lovelace")
        assert (user.identity_provider, user.external_id) == (ISSUER, "a1b2c3")
        assert not user.has_usable_password()
        assert list(user.custom_groups.all()) == [auditors]
        assert client.get("/").wsgi_request.user == user
        created = AccessLog.objects.get(event_type=AccessEventType.SSO_ACCOUNT_CREATED)
        assert created.user == user and created.metadata["method"] == "oidc"
        success = AccessLog.objects.get(event_type=AccessEventType.LOGIN_SUCCESS)
        assert success.metadata == {"method": "oidc", "groups_added": ["Auditors"]}
        # The request is consumed and the cookie forgotten.
        assert not SingleSignOnRequest.objects.exists()
        assert response.cookies[pending.COOKIE_NAME].value == ""

    def test_the_token_request_authenticates_the_client(self, client, issuer):
        _sign_in(client, issuer)
        token_request = next(request for request in issuer.requests if str(request.url) == TOKEN)
        expected = base64.b64encode(b"cairn:s3cret%3Awith%2Fodd%20chars").decode()
        assert token_request.headers["Authorization"] == f"Basic {expected}"
        form = parse_qs(token_request.content.decode())
        assert form["redirect_uri"] == ["http://testserver/accounts/sso/oidc/callback/"]
        assert "client_secret" not in form

    def test_the_next_sign_in_finds_the_account_by_its_subject_not_its_email(self, client, issuer):
        _sign_in(client, issuer)
        client.logout()
        issuer.claims["email"] = "ada.lovelace@acme.example"
        response = _sign_in(client, issuer)
        assert response["Location"] == "/"
        assert User.objects.filter(external_id="a1b2c3").count() == 1

    def test_mapped_groups_follow_the_provider_and_the_others_stay(self, client, issuer):
        auditors = GroupFactory(name="Auditors", identity_provider_groups=["grc-auditors"])
        owners = GroupFactory(name="Risk owners", identity_provider_groups=["grc-owners", "risk"])
        by_hand = GroupFactory(name="By hand")
        user = UserFactory(email="ada@acme.example", identity_provider=ISSUER, external_id="a1b2c3")
        auditors.users.add(user)
        by_hand.users.add(user)
        issuer.claims["groups"] = ["risk", "unknown"]
        _sign_in(client, issuer)
        assert set(user.custom_groups.all()) == {owners, by_hand}
        success = AccessLog.objects.get(event_type=AccessEventType.LOGIN_SUCCESS)
        assert success.metadata["groups_added"] == ["Risk owners"]
        assert success.metadata["groups_removed"] == ["Auditors"]

    def test_without_account_creation_a_stranger_is_refused(self, client, issuer, settings):
        settings.SSO_CREATE_USERS = False
        response = _sign_in(client, issuer)
        assert response["Location"] == reverse("accounts:login")
        assert not User.objects.filter(email="ada@acme.example").exists()
        failure = AccessLog.objects.get(event_type=AccessEventType.SSO_LOGIN_FAILED)
        assert failure.metadata == {"method": "oidc", "reason": "no_account"}
        assert failure.email_attempted == "ada@acme.example"

    def test_an_existing_account_is_not_taken_over_by_its_email(self, client, issuer):
        local = UserFactory(email="Ada@acme.example")
        response = _sign_in(client, issuer)
        assert response["Location"] == reverse("accounts:login")
        local.refresh_from_db()
        assert local.external_id == ""
        assert AccessLog.objects.get(event_type=AccessEventType.SSO_LOGIN_FAILED).metadata["reason"] == "email_already_used"

    def test_linking_takes_over_the_account_that_has_no_identity(self, client, issuer, settings):
        settings.SSO_LINK_EXISTING_USERS = True
        local = UserFactory(email="Ada@acme.example")
        response = _sign_in(client, issuer)
        assert response["Location"] == "/"
        local.refresh_from_db()
        assert (local.identity_provider, local.external_id) == (ISSUER, "a1b2c3")
        assert local.has_usable_password()
        assert AccessLog.objects.get(event_type=AccessEventType.LOGIN_SUCCESS).metadata["linked"] is True

    def test_linking_never_takes_an_account_of_another_identity(self, client, issuer, settings):
        settings.SSO_LINK_EXISTING_USERS = True
        UserFactory(email="ada@acme.example", identity_provider=ISSUER, external_id="someone-else")
        response = _sign_in(client, issuer)
        assert response["Location"] == reverse("accounts:login")

    @pytest.mark.parametrize("change", [{"is_active": False}, {"user_type": "robot"}])
    def test_an_account_that_cannot_sign_in_is_refused(self, client, issuer, change):
        UserFactory(email="ada@acme.example", identity_provider=ISSUER, external_id="a1b2c3", **change)
        response = _sign_in(client, issuer)
        assert response["Location"] == reverse("accounts:login")
        assert AccessLog.objects.get(event_type=AccessEventType.SSO_LOGIN_FAILED).metadata["reason"] == "account_unavailable"

    def test_the_password_lock_does_not_stop_the_identity_provider(self, client, issuer):
        from datetime import timedelta

        from django.utils import timezone

        user = UserFactory(email="ada@acme.example", identity_provider=ISSUER, external_id="a1b2c3",
                           locked_until=timezone.now() + timedelta(minutes=10), failed_login_attempts=5)
        assert _sign_in(client, issuer)["Location"] == "/"
        user.refresh_from_db()
        assert user.failed_login_attempts == 0

    def test_the_email_comes_from_the_user_information_when_the_token_has_none(self, client, issuer):
        issuer.overrides = {"email": None, "email_verified": None}
        issuer.userinfo = {"sub": "a1b2c3", "email": "ada@acme.example", "email_verified": True}
        assert _sign_in(client, issuer)["Location"] == "/"
        assert User.objects.filter(email="ada@acme.example").exists()

    def test_user_information_about_another_person_is_ignored(self, client, issuer):
        issuer.overrides = {"email": None, "email_verified": None}
        issuer.userinfo = {"sub": "intruder", "email": "boss@acme.example"}
        response = _sign_in(client, issuer)
        assert response["Location"] == reverse("accounts:login")
        assert not User.objects.filter(email="boss@acme.example").exists()

    @pytest.mark.parametrize("verified", [False, "false"])
    def test_an_email_the_provider_has_not_verified_is_refused(self, client, issuer, verified):
        issuer.overrides = {"email_verified": verified}
        response = _sign_in(client, issuer)
        assert response["Location"] == reverse("accounts:login")
        assert not User.objects.filter(email="ada@acme.example").exists()


class TestTheAnswerIsChecked:
    def _refused(self, client, issuer, reason_start):
        response = _sign_in(client, issuer)
        assert response["Location"] == reverse("accounts:login")
        assert not User.objects.filter(email="ada@acme.example").exists()
        reason = AccessLog.objects.get(event_type=AccessEventType.SSO_LOGIN_FAILED).metadata["reason"]
        assert reason.startswith(reason_start), reason

    def test_a_token_for_another_client(self, client, issuer):
        issuer.overrides = {"aud": "another-client"}
        self._refused(client, issuer, "id_token_refused")

    def test_a_token_of_another_issuer(self, client, issuer):
        issuer.overrides = {"iss": "https://evil.example.com"}
        self._refused(client, issuer, "id_token_refused")

    def test_an_expired_token(self, client, issuer):
        issuer.overrides = {"exp": int(time.time()) - 3600}
        self._refused(client, issuer, "id_token_refused")

    def test_a_token_of_another_sign_in(self, client, issuer):
        _, params = _leave(client)
        row = SingleSignOnRequest.objects.get(key=params["state"][0])
        issuer.expected_verifier = row.code_verifier
        issuer.nonce = "the-nonce-of-another-sign-in"
        response = client.get(reverse("accounts:sso-oidc-callback"),
                              {"code": issuer.authorization_code, "state": params["state"][0]})
        assert response["Location"] == reverse("accounts:login")
        assert AccessLog.objects.get(event_type=AccessEventType.SSO_LOGIN_FAILED).metadata["reason"] == "id_token_nonce_mismatch"

    def test_a_token_signed_by_a_key_the_issuer_does_not_publish(self, client, issuer):
        issuer.signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self._refused(client, issuer, "id_token_refused")

    def test_a_token_signed_with_a_shared_secret(self, client, issuer):
        issuer.algorithm, issuer.signing_key = "HS256", "a-secret-anybody-could-know-32-bytes!"
        self._refused(client, issuer, "id_token_algorithm_refused")

    def test_an_unsigned_token(self, client, issuer):
        issuer.algorithm, issuer.signing_key = "none", None
        self._refused(client, issuer, "id_token_algorithm_refused")

    def test_a_key_named_by_no_kid_of_the_issuer(self, client, issuer):
        issuer.headers = {"kid": "unknown"}
        self._refused(client, issuer, "no_key_of_the_issuer")

    def test_an_elliptic_key_published_by_the_issuer_is_used(self, client, issuer):
        key = ec.generate_private_key(ec.SECP256R1())
        jwk = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(key.public_key()))
        issuer.jwks["keys"].append({**jwk, "kid": "k2", "use": "sig"})
        issuer.algorithm, issuer.signing_key, issuer.headers = "ES256", key, {"kid": "k2"}
        assert _sign_in(client, issuer)["Location"] == "/"

    def test_a_token_refused_by_the_token_endpoint(self, client, issuer):
        issuer.token_status = 401
        self._refused(client, issuer, "token_refused")


class TestTheBrowserThatLeft:
    def test_an_answer_is_used_once(self, client, issuer):
        _, params = _leave(client)
        assert _come_back(client, issuer, params)["Location"] == "/"
        client.logout()
        client.cookies.load({pending.COOKIE_NAME: pending.signing.dumps(params["state"][0], salt=pending.COOKIE_SALT)})
        response = client.get(reverse("accounts:sso-oidc-callback"),
                              {"code": issuer.authorization_code, "state": params["state"][0]})
        assert response["Location"] == reverse("accounts:login")
        assert AccessLog.objects.get(event_type=AccessEventType.SSO_LOGIN_FAILED).metadata["reason"] == "unknown_or_expired_request"

    def test_an_answer_pushed_into_another_browser_is_refused(self, client, issuer):
        from django.test import Client

        _, params = _leave(client)
        row = SingleSignOnRequest.objects.get(key=params["state"][0])
        issuer.nonce, issuer.expected_verifier = row.nonce, row.code_verifier
        victim = Client()
        response = victim.get(reverse("accounts:sso-oidc-callback"),
                              {"code": issuer.authorization_code, "state": params["state"][0]})
        assert response["Location"] == reverse("accounts:login")
        assert not User.objects.filter(email="ada@acme.example").exists()
        # The sign-in of the browser that left is still there for it.
        assert SingleSignOnRequest.objects.filter(pk=row.pk).exists()

    def test_an_expired_sign_in_is_refused(self, client, issuer):
        from datetime import timedelta

        from django.utils import timezone

        _, params = _leave(client)
        SingleSignOnRequest.objects.update(created_at=timezone.now() - timedelta(minutes=11))
        response = _come_back(client, issuer, params)
        assert response["Location"] == reverse("accounts:login")

    def test_an_error_of_the_issuer_lands_on_the_sign_in_page(self, client, issuer):
        _, params = _leave(client)
        response = client.get(reverse("accounts:sso-oidc-callback"),
                              {"error": "access_denied", "state": params["state"][0]})
        assert response["Location"] == reverse("accounts:login")
        assert AccessLog.objects.get(event_type=AccessEventType.SSO_LOGIN_FAILED).metadata["reason"] == "issuer_error: access_denied"

    def test_the_next_address_stays_on_this_host(self, client, issuer):
        response = _sign_in(client, issuer, next_url="https://evil.example.com/")
        assert response["Location"] == "/"


class TestOffByDefault:
    def test_an_unconfigured_instance_shows_no_button_and_calls_nobody(self, client, settings, monkeypatch):
        settings.SSO_OIDC_ISSUER = ""
        settings.SSO_SAML_IDP_ENTITY_ID = ""
        calls = []
        monkeypatch.setattr(oidc, "transport", httpx.MockTransport(lambda request: calls.append(request)))
        page = client.get(reverse("accounts:login")).content.decode()
        assert "sso-login-btn" not in page
        for name in ("accounts:sso-oidc-login", "accounts:sso-oidc-callback", "accounts:sso-saml-login",
                     "accounts:sso-saml-metadata"):
            assert client.get(reverse(name)).status_code == 404
        assert client.post(reverse("accounts:sso-saml-acs"), {"SAMLResponse": "x"}).status_code == 404
        assert calls == []

    def test_a_configured_provider_has_its_button(self, client, issuer, settings):
        settings.SSO_OIDC_NAME = "Acme ID"
        page = client.get(reverse("accounts:login"), {"next": "/risks/"}).content.decode()
        assert "Sign in with Acme ID" in page
        assert 'href="/accounts/sso/oidc/login/?next=%2Frisks%2F"' in page
        # The page itself calls nobody.
        assert issuer.requests == []


def test_groups_without_mapping_are_never_touched(issuer):
    from accounts.sso.provisioning import sync_groups

    by_hand = GroupFactory(name="By hand")
    user = UserFactory()
    by_hand.users.add(user)
    assert sync_groups(user, ["anything"]) == ([], [])
    assert list(Group.objects.filter(users=user)) == [by_hand]


class TestSurfaces:
    def test_rest_describes_the_addresses_without_the_secret(self, client, issuer):
        admin = UserFactory(is_superuser=True)
        client.force_login(admin)
        data = client.get("/api/v1/sso/").json()["data"]
        assert data["oidc"]["enabled"] is True and data["saml"]["enabled"] is False
        assert data["oidc"]["redirect_uri"] == "http://testserver/accounts/sso/oidc/callback/"
        assert data["create_users"] is True and data["link_existing_users"] is False
        assert SECRET not in json.dumps(data)

    def test_rest_needs_the_configuration_permission(self, client, issuer):
        client.force_login(UserFactory())
        assert client.get("/api/v1/sso/").status_code == 403

    def test_rest_writes_the_mapping_of_a_group(self, client):
        client.force_login(UserFactory(is_superuser=True))
        group = GroupFactory(name="Auditors")
        response = client.patch(f"/api/v1/groups/{group.pk}/", {"identity_provider_groups": [" grc-auditors ", "grc-auditors"]},
                                content_type="application/json")
        assert response.status_code == 200, response.content
        group.refresh_from_db()
        assert group.identity_provider_groups == ["grc-auditors"]

    def test_rest_never_writes_the_identity_of_a_user(self, client):
        client.force_login(UserFactory(is_superuser=True))
        user = UserFactory()
        client.patch(f"/api/v1/users/{user.pk}/", {"external_id": "forged", "identity_provider": ISSUER},
                     content_type="application/json")
        user.refresh_from_db()
        assert (user.identity_provider, user.external_id) == ("", "")

    def test_the_group_form_reads_one_value_per_line(self, client):
        client.force_login(UserFactory(is_superuser=True))
        group = GroupFactory(name="Auditors")
        response = client.post(reverse("accounts:group-update", args=[group.pk]), {
            "name": "Auditors", "description": "", "identity_provider_groups": "grc-auditors\r\n\r\nGRC Auditors\r\ngrc-auditors",
        })
        assert response.status_code == 302
        group.refresh_from_db()
        assert group.identity_provider_groups == ["grc-auditors", "GRC Auditors"]
        page = client.get(reverse("accounts:group-detail", args=[group.pk])).content.decode()
        assert "GRC Auditors" in page
        form = client.get(reverse("accounts:group-update", args=[group.pk])).content.decode()
        assert "grc-auditors\nGRC Auditors" in form

    @staticmethod
    def _mcp(user, tool, arguments):
        from mcp.server import McpServer
        from mcp.tools import register_all_tools

        server = McpServer()
        register_all_tools(server)
        result = server.handle_request(json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments},
        }), user)
        return json.loads(result["result"]["content"][0]["text"])

    def test_mcp_maps_a_group_and_describes_single_sign_on(self, issuer):
        admin = UserFactory(is_superuser=True)
        group = GroupFactory(name="Auditors")
        mapped = self._mcp(admin, "set_group_identity_provider_groups",
                           {"id": str(group.pk), "identity_provider_groups": ["grc-auditors", " grc-auditors"]})
        assert mapped["identity_provider_groups"] == ["grc-auditors"]
        assert self._mcp(admin, "get_group", {"id": str(group.pk)})["identity_provider_groups"] == ["grc-auditors"]
        described = self._mcp(admin, "get_single_sign_on", {})
        assert described["oidc"]["issuer"] == ISSUER
        assert described["oidc"]["redirect_uri"] == "/accounts/sso/oidc/callback/"
        assert SECRET not in json.dumps(described)

    def test_mcp_needs_the_permissions(self, issuer):
        reader = UserFactory()
        group = GroupFactory(name="Auditors")
        refused = self._mcp(reader, "set_group_identity_provider_groups",
                            {"id": str(group.pk), "identity_provider_groups": ["grc-auditors"]})
        assert "error" in refused or refused.get("isError")
        group.refresh_from_db()
        assert group.identity_provider_groups == []
