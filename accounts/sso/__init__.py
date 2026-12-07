# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Single sign-on : a person signs in with the account of their organization.

Two protocols, each off until its settings name an identity provider :

- OpenID Connect (``oidc``) : authorization code flow with PKCE, state and
  nonce; the ID token is checked against the keys the issuer publishes;
- SAML 2.0 (``saml``) : an unsigned request sent by redirect, a signed
  response posted back by the browser and checked against the certificate
  the operator gave.

The identity always comes from what the identity provider signed for the
person signing in (``Identity``), never from something the browser sends on
its own. ``provisioning.account_for`` turns it into an account, created or
linked only as the settings allow, and sets the members of the mapped groups.
"""

from dataclasses import dataclass, field
from urllib.parse import urlencode

from django.conf import settings
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

OIDC = "oidc"
SAML = "saml"
PROTOCOLS = (OIDC, SAML)

#: Seconds a sign-in may spend at the identity provider.
REQUEST_SECONDS = 600
#: Seconds of clock difference accepted with the identity provider.
LEEWAY = 60

FAILED = _("Single sign-on failed. Try again, or ask your administrator.")
EXPIRED = _("The sign-in took too long or was already used. Try again.")
NO_EMAIL = _("The identity provider sent no email address.")
UNVERIFIED = _("The identity provider has not verified this email address.")
NO_ACCOUNT = _("No account matches this identity. Ask your administrator to create yours.")
EMAIL_TAKEN = _("An account already uses this email address. Ask your administrator to link it to single sign-on.")
UNAVAILABLE = _("This account cannot sign in. Ask your administrator.")


class SingleSignOnRefused(Exception):
    """The sign-in stops here : ``reason`` is logged, ``message`` is shown."""

    def __init__(self, reason, message=FAILED, *, email=""):
        super().__init__(reason)
        self.reason = reason
        self.message = message
        self.email = email


@dataclass(frozen=True)
class Identity:
    """A person as the identity provider asserted them, once every check passed."""

    protocol: str
    #: The issuer (OpenID Connect) or the entity ID (SAML) of the provider.
    provider: str
    #: What the provider names the person by : stable, unlike the email.
    subject: str
    email: str = ""
    first_name: str = ""
    last_name: str = ""
    groups: tuple = field(default_factory=tuple)


def oidc_enabled():
    return bool(settings.SSO_OIDC_ISSUER)


def saml_enabled():
    return bool(settings.SSO_SAML_IDP_ENTITY_ID)


def enabled():
    return oidc_enabled() or saml_enabled()


def absolute(request, path):
    """``path`` as an absolute address : under ``SITE_URL`` when set, else the request's host.

    Without a request (an MCP tool) and without ``SITE_URL``, the path alone.
    """
    base = (getattr(settings, "SITE_URL", "") or "").strip().rstrip("/")
    if base:
        return f"{base}{path}"
    return request.build_absolute_uri(path) if request is not None else path


def describe(request=None):
    """What an administrator gives the identity provider, and how sign-ins are handled.

    Never the client secret. Same answer over REST (``/api/v1/sso/``)
    and MCP (``get_single_sign_on``).
    """
    metadata = absolute(request, reverse("accounts:sso-saml-metadata"))
    return {
        "oidc": {
            "enabled": oidc_enabled(),
            "name": settings.SSO_OIDC_NAME,
            "issuer": settings.SSO_OIDC_ISSUER,
            "client_id": settings.SSO_OIDC_CLIENT_ID,
            "scopes": settings.SSO_OIDC_SCOPES.split(),
            "groups_claim": settings.SSO_OIDC_GROUPS_CLAIM,
            "redirect_uri": absolute(request, reverse("accounts:sso-oidc-callback")),
        },
        "saml": {
            "enabled": saml_enabled(),
            "name": settings.SSO_SAML_NAME,
            "identity_provider_entity_id": settings.SSO_SAML_IDP_ENTITY_ID,
            "identity_provider_sso_url": settings.SSO_SAML_IDP_SSO_URL,
            "service_provider_entity_id": settings.SSO_SAML_SP_ENTITY_ID or metadata,
            "assertion_consumer_service_url": absolute(request, reverse("accounts:sso-saml-acs")),
            "metadata_url": metadata,
            "email_attribute": settings.SSO_SAML_EMAIL_ATTRIBUTE,
            "groups_attribute": settings.SSO_SAML_GROUPS_ATTRIBUTE,
        },
        "create_users": settings.SSO_CREATE_USERS,
        "link_existing_users": settings.SSO_LINK_EXISTING_USERS,
    }


def providers(next_url=""):
    """The buttons of the sign-in page : one per provider configured, none otherwise."""
    query = f"?{urlencode({'next': next_url})}" if next_url else ""
    buttons = []
    if oidc_enabled():
        buttons.append({"protocol": OIDC, "name": settings.SSO_OIDC_NAME or "OpenID Connect",
                        "url": reverse("accounts:sso-oidc-login") + query})
    if saml_enabled():
        buttons.append({"protocol": SAML, "name": settings.SSO_SAML_NAME or "SAML 2.0",
                        "url": reverse("accounts:sso-saml-login") + query})
    return buttons
