# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The pages of single sign-on : leaving for the identity provider, and coming back.

Each answers *not found* while its protocol is not configured. A refusal is
written to the access log with its reason, and the person lands on the
sign-in page with a message that does not detail it.
"""

import logging
import re

from django.contrib import messages
from django.contrib.auth import login
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from accounts.constants import AccessEventType
from accounts.models import AccessLog
from accounts.signals import _get_client_ip, _get_user_agent
from accounts.sso import (
    OIDC,
    SAML,
    SingleSignOnRefused,
    oidc,
    oidc_enabled,
    pending,
    provisioning,
    saml,
    saml_enabled,
)
from core.redirects import safe_redirect_target

logger = logging.getLogger(__name__)

BACKEND = "accounts.backends.SingleSignOnBackend"


def _refused(request, protocol, exc):
    logger.warning("Single sign-on (%s) refused : %s", protocol, exc.reason)
    AccessLog.objects.create(
        email_attempted=exc.email[:255],
        event_type=AccessEventType.SSO_LOGIN_FAILED,
        ip_address=_get_client_ip(request),
        user_agent=_get_user_agent(request),
        metadata={"method": protocol, "reason": exc.reason[:200]},
    )
    messages.error(request, exc.message)
    return pending.forget(redirect("accounts:login"), protocol)


def _sign_in(request, protocol, identity, next_url):
    sign_in = provisioning.account_for(identity)
    user = sign_in.user
    if sign_in.created:
        AccessLog.objects.create(
            user=user, email_attempted=user.email, event_type=AccessEventType.SSO_ACCOUNT_CREATED,
            ip_address=_get_client_ip(request), user_agent=_get_user_agent(request),
            metadata={"method": protocol, "identity_provider": identity.provider},
        )
    # Read by the access log entry of the sign-in (accounts.signals).
    user.access_log_metadata = {
        "method": protocol,
        **({"linked": True} if sign_in.linked else {}),
        **({"groups_added": sign_in.groups_added} if sign_in.groups_added else {}),
        **({"groups_removed": sign_in.groups_removed} if sign_in.groups_removed else {}),
    }
    login(request, user, backend=BACKEND)
    return pending.forget(redirect(safe_redirect_target(request, next_url)), protocol)


class SingleSignOnStartView(View):
    """Send the browser to the identity provider, with a request this browser alone can answer."""

    protocol = None

    def get(self, request):
        next_url = safe_redirect_target(request, request.GET.get("next"))
        try:
            if self.protocol == OIDC and oidc_enabled():
                address, row = oidc.start(request, next_url)
            elif self.protocol == SAML and saml_enabled():
                row = pending.start(SAML, key=saml.new_request_id(), next_url=next_url)
                address = saml.redirect_url(request, row.key)
            else:
                raise Http404
        except SingleSignOnRefused as exc:
            return _refused(request, self.protocol, exc)
        return pending.bind(redirect(address), self.protocol, row.key)


class OidcCallbackView(View):
    """Where the OpenID Connect issuer sends the browser back, with a code and the state."""

    def get(self, request):
        if not oidc_enabled():
            raise Http404
        try:
            row = pending.take(request, OIDC, request.GET.get("state", ""))
            if request.GET.get("error"):
                # An OAuth error code is made of these characters (RFC 6749 §4.1.2.1) : anything
                # else is dropped before it reaches the log.
                code = re.sub(r"[^A-Za-z0-9_.-]", "", request.GET["error"])[:60]
                raise SingleSignOnRefused(f"issuer_error: {code}")
            identity = oidc.identity_from_code(request, request.GET.get("code", ""), row)
            return _sign_in(request, OIDC, identity, row.next_url)
        except SingleSignOnRefused as exc:
            return _refused(request, OIDC, exc)


@method_decorator(csrf_exempt, name="dispatch")
class SamlAssertionConsumerView(View):
    """Where the identity provider posts its signed response (HTTP-POST binding).

    Exempt from the CSRF check : the post comes from the identity provider's
    page. What protects it is the signature of the response and the request it
    must answer, which only the browser that left can name (``pending``).
    """

    def post(self, request):
        if not saml_enabled():
            raise Http404
        try:
            identity, in_response_to = saml.identity_from_response(request, request.POST.get("SAMLResponse", ""))
            row = pending.take(request, SAML, in_response_to)
            return _sign_in(request, SAML, identity, row.next_url)
        except SingleSignOnRefused as exc:
            return _refused(request, SAML, exc)


class SamlMetadataView(View):
    """The metadata of this instance as a SAML service provider, to give the identity provider."""

    def get(self, request):
        if not saml_enabled():
            raise Http404
        response = HttpResponse(saml.metadata_xml(request), content_type="application/samlmetadata+xml")
        response["Content-Disposition"] = 'inline; filename="cairn-saml-metadata.xml"'
        return response
