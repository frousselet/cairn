# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""OpenID Connect : authorization code flow with PKCE (RFC 7636), state and nonce.

1. :func:`start` records the sign-in (state, nonce, verifier) and answers the
   address of the issuer's authorization endpoint;
2. the issuer sends the browser back to the callback with a code and the state;
   the view consumes the sign-in the state names (``pending.take``);
3. :func:`identity_from_code` exchanges the code at the token endpoint and
   checks the ID token : signed with an asymmetric algorithm by a key of the
   issuer's ``jwks_uri`` (never a key the token names), issued by the
   configured issuer, for this client, in its validity window, carrying the
   nonce of this sign-in and a subject.

Every endpoint comes from the issuer's OpenID configuration, whose ``issuer``
must be the configured one, and is an https address. The server calls the
issuer only : configuration, keys, token, and the user information endpoint
when the ID token carries no email.
"""

import base64
import hashlib
import logging
import time
from urllib.parse import quote, urlencode

import httpx
import jwt
from django.conf import settings
from django.urls import reverse

from accounts.sso import (
    LEEWAY,
    NO_EMAIL,
    OIDC,
    UNVERIFIED,
    Identity,
    SingleSignOnRefused,
    absolute,
    pending,
)

logger = logging.getLogger(__name__)

#: Asymmetric algorithms only : never ``none``, never a shared secret (HS*).
ALGORITHMS = ("RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512")
HTTP_TIMEOUT = 10
#: Seconds the configuration and the keys of the issuer are kept.
CACHE_SECONDS = 300

#: An ``httpx`` transport the tests put in place of the network.
transport = None

_cache = {}


def _client():
    return httpx.Client(timeout=HTTP_TIMEOUT, follow_redirects=False, transport=transport)


def _get_json(url, **kwargs):
    try:
        with _client() as client:
            response = client.get(url, **kwargs)
            response.raise_for_status()
            data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise SingleSignOnRefused(f"issuer_unreachable: {type(exc).__name__}") from None
    if not isinstance(data, dict):
        raise SingleSignOnRefused("issuer_answer_not_an_object")
    return data


def _cached(key, loader):
    entry = _cache.get(key)
    if entry and entry[0] > time.monotonic():
        return entry[1]
    value = loader()
    _cache[key] = (time.monotonic() + CACHE_SECONDS, value)
    return value


def clear_cache():
    _cache.clear()


def _https(value):
    return isinstance(value, str) and value.startswith("https://")


def configuration():
    """The OpenID configuration of the issuer, checked."""
    issuer = settings.SSO_OIDC_ISSUER

    def load():
        data = _get_json(f"{issuer.rstrip('/')}/.well-known/openid-configuration")
        if data.get("issuer") != issuer:
            raise SingleSignOnRefused("configuration_of_another_issuer")
        for name in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
            if not _https(data.get(name)):
                raise SingleSignOnRefused(f"configuration_without_https_{name}")
        if data.get("userinfo_endpoint") is not None and not _https(data["userinfo_endpoint"]):
            raise SingleSignOnRefused("configuration_without_https_userinfo_endpoint")
        return data

    return _cached(("configuration", issuer), load)


def _key_set(jwks_uri, *, fresh=False):
    if fresh:
        _cache.pop(("keys", jwks_uri), None)

    def load():
        try:
            return jwt.PyJWKSet.from_dict(_get_json(jwks_uri))
        except jwt.PyJWTError:
            raise SingleSignOnRefused("issuer_keys_unusable") from None

    return _cached(("keys", jwks_uri), load)


def redirect_uri(request):
    return absolute(request, reverse("accounts:sso-oidc-callback"))


def _challenge(verifier):
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def start(request, next_url):
    """The address of the authorization endpoint, and the recorded sign-in."""
    config = configuration()
    row = pending.start(
        OIDC, key=pending.new_key(), nonce=pending.new_key(), code_verifier=pending.new_key() + pending.new_key(),
        next_url=next_url,
    )
    query = urlencode({
        "response_type": "code",
        "client_id": settings.SSO_OIDC_CLIENT_ID,
        "redirect_uri": redirect_uri(request),
        "scope": settings.SSO_OIDC_SCOPES,
        "state": row.key,
        "nonce": row.nonce,
        "code_challenge": _challenge(row.code_verifier),
        "code_challenge_method": "S256",
    })
    endpoint = config["authorization_endpoint"]
    return f"{endpoint}{'&' if '?' in endpoint else '?'}{query}", row


def _tokens(config, request, code, verifier):
    body = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri(request),
        "code_verifier": verifier,
    }
    headers = {"Accept": "application/json"}
    secret = settings.SSO_OIDC_CLIENT_SECRET
    client_id = settings.SSO_OIDC_CLIENT_ID
    methods = config.get("token_endpoint_auth_methods_supported") or ["client_secret_basic"]
    if secret and "client_secret_basic" not in methods and "client_secret_post" in methods:
        body.update(client_id=client_id, client_secret=secret)
    elif secret:
        # RFC 6749 §2.3.1 : both parts form-encoded before the Basic encoding.
        pair = f"{quote(client_id, safe='')}:{quote(secret, safe='')}".encode()
        headers["Authorization"] = "Basic " + base64.b64encode(pair).decode("ascii")
    else:
        body["client_id"] = client_id
    try:
        with _client() as client:
            response = client.post(config["token_endpoint"], data=body, headers=headers)
            data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise SingleSignOnRefused(f"token_endpoint_unreachable: {type(exc).__name__}") from None
    if not isinstance(data, dict) or response.status_code != 200 or not isinstance(data.get("id_token"), str):
        error = data.get("error") if isinstance(data, dict) else None
        raise SingleSignOnRefused(f"token_refused: {str(error or response.status_code)[:60]}")
    return data


#: The key types an asymmetric algorithm is checked with.
KEY_TYPES = {"RS": "RSA", "PS": "RSA", "ES": "EC"}


def _signing_key(config, header):
    """The key of the issuer that signed the token : named by its ``kid``, of the algorithm's type."""
    kid = header.get("kid")
    algorithm = header["alg"]
    for fresh in (False, True):
        keys = [
            key for key in _key_set(config["jwks_uri"], fresh=fresh).keys
            if key.public_key_use in (None, "sig") and key.key_type == KEY_TYPES[algorithm[:2]]
            and key._jwk_data.get("alg") in (None, algorithm)
        ]
        if kid is not None:
            keys = [key for key in keys if key.key_id == kid]
        if len(keys) == 1:
            return keys[0]
        if kid is None:
            break
    raise SingleSignOnRefused("no_key_of_the_issuer_for_the_token")


def verify_id_token(config, token, nonce):
    """The claims of ``token`` once every check passed."""
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise SingleSignOnRefused("id_token_not_a_jwt") from None
    algorithm = header.get("alg")
    if algorithm not in ALGORITHMS:
        raise SingleSignOnRefused("id_token_algorithm_refused")
    key = _signing_key(config, header)
    client_id = settings.SSO_OIDC_CLIENT_ID
    try:
        claims = jwt.decode(
            token, key.key, algorithms=[algorithm], audience=client_id, issuer=settings.SSO_OIDC_ISSUER,
            leeway=LEEWAY, options={"require": ["iss", "sub", "aud", "exp", "iat"]},
        )
    except jwt.PyJWTError as exc:
        raise SingleSignOnRefused(f"id_token_refused: {type(exc).__name__}") from None
    audience = claims["aud"]
    if isinstance(audience, list) and len(audience) > 1 and claims.get("azp") != client_id:
        raise SingleSignOnRefused("id_token_for_several_audiences_without_azp")
    if not isinstance(claims.get("nonce"), str) or not nonce or claims["nonce"] != nonce:
        raise SingleSignOnRefused("id_token_nonce_mismatch")
    if not str(claims.get("sub") or "").strip():
        raise SingleSignOnRefused("id_token_without_subject")
    return claims


def _userinfo(config, access_token, subject):
    endpoint = config.get("userinfo_endpoint")
    if not endpoint or not isinstance(access_token, str):
        return {}
    data = _get_json(endpoint, headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"})
    # OpenID Connect Core §5.3.2 : the answer is about the person of the ID token, or ignored.
    return data if data.get("sub") == subject else {}


def _verified(value):
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return value is True


def _groups(value):
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list):
        return tuple(str(item) for item in value if isinstance(item, (str, int)))
    return ()


def identity_from_code(request, code, row):
    """The identity the issuer asserts for the code of the sign-in ``row``."""
    if not code:
        raise SingleSignOnRefused("callback_without_code")
    config = configuration()
    tokens = _tokens(config, request, code, row.code_verifier)
    claims = verify_id_token(config, tokens["id_token"], row.nonce)
    subject = str(claims["sub"])
    if not claims.get("email"):
        extra = _userinfo(config, tokens.get("access_token"), subject)
        claims = {**extra, **claims, "email": extra.get("email"), "email_verified": extra.get("email_verified")}
    email = str(claims.get("email") or "").strip()
    if not email:
        raise SingleSignOnRefused("no_email", NO_EMAIL)
    if "email_verified" in claims and claims["email_verified"] is not None and not _verified(claims["email_verified"]):
        raise SingleSignOnRefused("email_not_verified", UNVERIFIED, email=email)
    first_name = str(claims.get("given_name") or "").strip()
    last_name = str(claims.get("family_name") or "").strip()
    if not first_name and not last_name:
        last_name = str(claims.get("name") or "").strip()
    return Identity(
        protocol=OIDC, provider=settings.SSO_OIDC_ISSUER, subject=subject, email=email,
        first_name=first_name, last_name=last_name,
        groups=_groups(claims.get(settings.SSO_OIDC_GROUPS_CLAIM)) if settings.SSO_OIDC_GROUPS_CLAIM else (),
    )
