# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The sign-in waiting for the identity provider's answer.

A row of ``SingleSignOnRequest`` holds what the answer is checked against
(the OpenID Connect nonce and PKCE verifier, the address to land on); the
browser that left holds its key in a signed cookie. The answer is accepted
once, from that browser, within ``REQUEST_SECONDS`` : an answer obtained for
another person and pushed into this browser finds no cookie that names it.

The cookie is ``SameSite=Lax`` for OpenID Connect, whose answer is a
navigation; the SAML answer is a cross-site POST, which a ``Lax`` cookie does
not follow, so it is ``SameSite=None`` there (and requires HTTPS, as
``Secure`` does).
"""

import secrets
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from accounts.sso import EXPIRED, REQUEST_SECONDS, SAML, SingleSignOnRefused

COOKIE_NAME = "cairn_sso"
COOKIE_PATH = "/accounts/sso/"
COOKIE_SALT = "accounts.sso.pending"


def new_key():
    return secrets.token_urlsafe(32)


def start(protocol, *, key, nonce="", code_verifier="", next_url=""):
    """Record a sign-in that leaves for the identity provider."""
    from accounts.models import SingleSignOnRequest

    SingleSignOnRequest.objects.filter(created_at__lt=timezone.now() - timedelta(seconds=REQUEST_SECONDS)).delete()
    return SingleSignOnRequest.objects.create(
        protocol=protocol, key=key, nonce=nonce, code_verifier=code_verifier, next_url=next_url[:2000],
    )


def _same_site(protocol):
    if protocol == SAML and settings.SESSION_COOKIE_SECURE:
        return "None"
    return "Lax"


def bind(response, protocol, key):
    """Give the browser the key of its sign-in."""
    response.set_cookie(
        COOKIE_NAME, signing.dumps(key, salt=COOKIE_SALT), max_age=REQUEST_SECONDS, path=COOKIE_PATH,
        secure=settings.SESSION_COOKIE_SECURE, httponly=True, samesite=_same_site(protocol),
    )
    return response


def forget(response, protocol):
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, samesite=_same_site(protocol))
    return response


def take(request, protocol, key):
    """The sign-in ``key`` answers, consumed : refused unless this browser started it."""
    from accounts.models import SingleSignOnRequest

    try:
        bound = signing.loads(request.COOKIES.get(COOKIE_NAME, ""), salt=COOKIE_SALT, max_age=REQUEST_SECONDS)
    except signing.BadSignature:
        raise SingleSignOnRefused("no_request_in_this_browser", EXPIRED) from None
    if not key or not isinstance(bound, str) or not constant_time_compare(bound, str(key)):
        raise SingleSignOnRefused("request_of_another_browser", EXPIRED)
    cutoff = timezone.now() - timedelta(seconds=REQUEST_SECONDS)
    row = SingleSignOnRequest.objects.filter(protocol=protocol, key=key, created_at__gte=cutoff).first()
    if row is None:
        raise SingleSignOnRefused("unknown_or_expired_request", EXPIRED)
    deleted, _ = SingleSignOnRequest.objects.filter(pk=row.pk).delete()
    if not deleted:
        raise SingleSignOnRefused("request_already_answered", EXPIRED)
    return row
