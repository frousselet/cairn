# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""SAML 2.0 : Web Browser SSO profile, SP-initiated only.

The request is an unsigned ``AuthnRequest`` sent by the HTTP-Redirect binding;
the identity provider posts its ``Response`` back to the assertion consumer
service (HTTP-POST binding). An answer nobody asked for (IdP-initiated) is
refused : every response must answer a request of the browser that posts it.

A response is accepted when, in this order :

1. it is a ``samlp:Response`` without a document type declaration (no entity
   can be declared, no external resource is ever loaded);
2. the ``Response`` or its single ``Assertion`` carries a signature that one of
   the configured certificates verifies (SHA-256 or stronger), and from there
   on only what that signature covers is read (*see what is signed*);
3. its status is ``Success``, and a signed ``Response`` is addressed to this
   assertion consumer service;
4. the assertion is issued by the configured entity ID, is not encrypted,
   names its subject with an identifier that is not transient, is confirmed
   for the bearer at this address, before ``NotOnOrAfter``, in answer to a
   request (``InResponseTo``), and is restricted to this service provider
   within its validity window.

The server calls nobody : the browser carries both messages.
"""

import base64
import secrets
import zlib
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from cryptography import x509
from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from lxml import etree
from signxml import SignatureConfiguration, XMLVerifier
from signxml.exceptions import SignXMLException

from accounts.sso import LEEWAY, NO_EMAIL, SAML, Identity, SingleSignOnRefused, absolute

PROTOCOL = "urn:oasis:names:tc:SAML:2.0:protocol"
ASSERTION = "urn:oasis:names:tc:SAML:2.0:assertion"
METADATA = "urn:oasis:names:tc:SAML:2.0:metadata"
SIGNATURE = "http://www.w3.org/2000/09/xmldsig#"
ENCRYPTION = "http://www.w3.org/2001/04/xmlenc#"
POST_BINDING = "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
SUCCESS = "urn:oasis:names:tc:SAML:2.0:status:Success"
BEARER = "urn:oasis:names:tc:SAML:2.0:cm:bearer"
TRANSIENT = "urn:oasis:names:tc:SAML:2.0:nameid-format:transient"
PERSISTENT = "urn:oasis:names:tc:SAML:2.0:nameid-format:persistent"
EMAIL_FORMAT = "urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress"

#: Bytes of an encoded response accepted : far above what an assertion weighs.
MAX_RESPONSE_LENGTH = 512 * 1024

#: The usual names of the attributes, tried in order when no setting names one.
EMAIL_ATTRIBUTES = (
    "email", "mail", "emailaddress", "urn:oid:0.9.2342.19200300.100.1.3",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress",
)
FIRST_NAME_ATTRIBUTES = (
    "givenName", "given_name", "firstName", "urn:oid:2.5.4.42",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/givenname",
)
LAST_NAME_ATTRIBUTES = (
    "sn", "surname", "family_name", "lastName", "urn:oid:2.5.4.4",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/surname",
)
GROUP_ATTRIBUTES = (
    "groups", "memberOf", "Group", "http://schemas.microsoft.com/ws/2008/06/identity/claims/groups",
    "http://schemas.xmlsoap.org/claims/Group", "urn:oid:1.3.6.1.4.1.5923.1.5.1.1",
)


def _q(namespace, tag):
    return f"{{{namespace}}}{tag}"


def _parser():
    return etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False, dtd_validation=False, huge_tree=False,
    )


def acs_url(request):
    return absolute(request, reverse("accounts:sso-saml-acs"))


def metadata_url(request):
    return absolute(request, reverse("accounts:sso-saml-metadata"))


def sp_entity_id(request):
    return settings.SSO_SAML_SP_ENTITY_ID or metadata_url(request)


def _instant(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def metadata_xml(request):
    """The metadata of this service provider, for the identity provider."""
    root = etree.Element(_q(METADATA, "EntityDescriptor"), nsmap={"md": METADATA}, entityID=sp_entity_id(request))
    descriptor = etree.SubElement(
        root, _q(METADATA, "SPSSODescriptor"), AuthnRequestsSigned="false", WantAssertionsSigned="true",
        protocolSupportEnumeration=PROTOCOL,
    )
    for name_format in (PERSISTENT, EMAIL_FORMAT):
        etree.SubElement(descriptor, _q(METADATA, "NameIDFormat")).text = name_format
    etree.SubElement(
        descriptor, _q(METADATA, "AssertionConsumerService"), Binding=POST_BINDING, Location=acs_url(request),
        index="0", isDefault="true",
    )
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8")


def new_request_id():
    # An xs:ID cannot start with a digit.
    return "_" + secrets.token_hex(20)


def redirect_url(request, request_id):
    """The address that carries the request to the identity provider (HTTP-Redirect binding)."""
    destination = settings.SSO_SAML_IDP_SSO_URL
    root = etree.Element(
        _q(PROTOCOL, "AuthnRequest"), nsmap={"samlp": PROTOCOL, "saml": ASSERTION},
        ID=request_id, Version="2.0", IssueInstant=_instant(timezone.now()), Destination=destination,
        ProtocolBinding=POST_BINDING, AssertionConsumerServiceURL=acs_url(request),
    )
    etree.SubElement(root, _q(ASSERTION, "Issuer")).text = sp_entity_id(request)
    etree.SubElement(root, _q(PROTOCOL, "NameIDPolicy"), AllowCreate="true")
    compressor = zlib.compressobj(wbits=-15)
    deflated = compressor.compress(etree.tostring(root)) + compressor.flush()
    query = urlencode({"SAMLRequest": base64.b64encode(deflated).decode("ascii")})
    return f"{destination}{'&' if '?' in destination else '?'}{query}"


def certificates():
    """The signing certificates of the identity provider, from the setting."""
    raw = settings.SSO_SAML_IDP_CERTIFICATE.replace("\\n", "\n").strip()
    try:
        if "-----BEGIN CERTIFICATE-----" in raw:
            return x509.load_pem_x509_certificates(raw.encode("ascii"))
        return [
            x509.load_der_x509_certificate(base64.b64decode("".join(part.split()), validate=True))
            for part in raw.split(",") if part.strip()
        ]
    except ValueError:
        raise SingleSignOnRefused("identity_provider_certificate_unreadable") from None


def _verified(document, location, expected_tag):
    """The element the signature at ``location`` covers, verified by a certificate of the provider."""
    config = SignatureConfiguration(location=location, expect_references=1)
    for certificate in certificates():
        try:
            result = XMLVerifier().verify(document, x509_cert=certificate, parser=_parser(), expect_config=config)
        except (SignXMLException, ValueError, etree.XMLSyntaxError):
            continue
        signed = result.signed_xml
        if signed is None or signed.tag != expected_tag:
            raise SingleSignOnRefused("signature_covers_another_element")
        return signed
    raise SingleSignOnRefused("signature_not_verified")


def _time(value, name):
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise SingleSignOnRefused(f"unreadable_{name}") from None
    if moment.tzinfo is None:
        raise SingleSignOnRefused(f"{name}_without_time_zone")
    return moment


def _attributes(assertion):
    values = {}
    for attribute in assertion.iterfind(f"{_q(ASSERTION, 'AttributeStatement')}/{_q(ASSERTION, 'Attribute')}"):
        found = [
            (value.text or "").strip() for value in attribute.iterfind(_q(ASSERTION, "AttributeValue"))
            if (value.text or "").strip()
        ]
        for name in (attribute.get("Name"), attribute.get("FriendlyName")):
            if name:
                values.setdefault(name, []).extend(found)
    return values


def _first(attributes, names):
    for name in names:
        if attributes.get(name):
            return attributes[name]
    return []


def _confirmed_request(subject, acs, now, leeway):
    """The ``InResponseTo`` of a bearer confirmation for this address, still valid."""
    for confirmation in subject.iterfind(_q(ASSERTION, "SubjectConfirmation")):
        data = confirmation.find(_q(ASSERTION, "SubjectConfirmationData"))
        if confirmation.get("Method") != BEARER or data is None:
            continue
        if data.get("Recipient") != acs or not data.get("NotOnOrAfter") or not data.get("InResponseTo"):
            continue
        if _time(data.get("NotOnOrAfter"), "confirmation_end") <= now - leeway:
            continue
        if data.get("NotBefore") and _time(data.get("NotBefore"), "confirmation_start") > now + leeway:
            continue
        return data.get("InResponseTo")
    raise SingleSignOnRefused("no_valid_bearer_confirmation")


def _check_conditions(assertion, audience, now, leeway):
    conditions = assertion.find(_q(ASSERTION, "Conditions"))
    if conditions is None:
        raise SingleSignOnRefused("assertion_without_conditions")
    if conditions.get("NotBefore") and _time(conditions.get("NotBefore"), "not_before") > now + leeway:
        raise SingleSignOnRefused("assertion_not_yet_valid")
    if conditions.get("NotOnOrAfter") and _time(conditions.get("NotOnOrAfter"), "not_on_or_after") <= now - leeway:
        raise SingleSignOnRefused("assertion_expired")
    restrictions = conditions.findall(_q(ASSERTION, "AudienceRestriction"))
    if not restrictions:
        raise SingleSignOnRefused("assertion_without_audience")
    for restriction in restrictions:
        if audience not in [(item.text or "").strip() for item in restriction.iterfind(_q(ASSERTION, "Audience"))]:
            raise SingleSignOnRefused("assertion_for_another_audience")


def identity_from_response(request, encoded):
    """The identity a posted response asserts, and the request it answers."""
    encoded = "".join((encoded or "").split())
    if not encoded or len(encoded) > MAX_RESPONSE_LENGTH:
        raise SingleSignOnRefused("no_response")
    try:
        document = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise SingleSignOnRefused("response_not_base64") from None
    if b"<!DOCTYPE" in document.upper():
        raise SingleSignOnRefused("response_with_document_type")
    try:
        root = etree.fromstring(document, _parser())
    except etree.XMLSyntaxError:
        raise SingleSignOnRefused("response_not_xml") from None
    if root.tag != _q(PROTOCOL, "Response"):
        raise SingleSignOnRefused("not_a_response")

    if root.find(_q(SIGNATURE, "Signature")) is not None:
        response = _verified(document, "./", _q(PROTOCOL, "Response"))
        assertions = response.findall(_q(ASSERTION, "Assertion"))
        if response.find(_q(ASSERTION, "EncryptedAssertion")) is not None:
            raise SingleSignOnRefused("encrypted_assertion")
        if len(assertions) != 1:
            raise SingleSignOnRefused("not_one_assertion")
        assertion = assertions[0]
        destination = response.get("Destination")
        if destination is not None and destination != acs_url(request):
            raise SingleSignOnRefused("response_for_another_destination")
    else:
        if root.find(_q(ASSERTION, "EncryptedAssertion")) is not None:
            raise SingleSignOnRefused("encrypted_assertion")
        if len(root.findall(_q(ASSERTION, "Assertion"))) != 1:
            raise SingleSignOnRefused("not_one_assertion")
        response = root
        assertion = _verified(document, f"./{_q(ASSERTION, 'Assertion')}/", _q(ASSERTION, "Assertion"))

    status = response.find(f"{_q(PROTOCOL, 'Status')}/{_q(PROTOCOL, 'StatusCode')}")
    if status is None or status.get("Value") != SUCCESS:
        raise SingleSignOnRefused("identity_provider_status_not_success")

    issuer = assertion.findtext(_q(ASSERTION, "Issuer"))
    if (issuer or "").strip() != settings.SSO_SAML_IDP_ENTITY_ID:
        raise SingleSignOnRefused("assertion_of_another_issuer")
    subject = assertion.find(_q(ASSERTION, "Subject"))
    name_id = subject.find(_q(ASSERTION, "NameID")) if subject is not None else None
    if name_id is None or not (name_id.text or "").strip():
        raise SingleSignOnRefused("assertion_without_name_id")
    if name_id.get("Format") == TRANSIENT:
        raise SingleSignOnRefused("transient_name_id")

    now = timezone.now()
    leeway = timedelta(seconds=LEEWAY)
    acs = acs_url(request)
    in_response_to = _confirmed_request(subject, acs, now, leeway)
    if response is not root and response.get("InResponseTo") not in (None, in_response_to):
        raise SingleSignOnRefused("response_answers_another_request")
    _check_conditions(assertion, sp_entity_id(request), now, leeway)

    attributes = _attributes(assertion)
    subject_value = name_id.text.strip()
    if settings.SSO_SAML_EMAIL_ATTRIBUTE:
        emails = attributes.get(settings.SSO_SAML_EMAIL_ATTRIBUTE, [])
    else:
        emails = _first(attributes, EMAIL_ATTRIBUTES)
    email = emails[0] if emails else ""
    if not email and (name_id.get("Format") == EMAIL_FORMAT or "@" in subject_value):
        email = subject_value
    if not email:
        raise SingleSignOnRefused("no_email", NO_EMAIL)
    if settings.SSO_SAML_GROUPS_ATTRIBUTE:
        groups = attributes.get(settings.SSO_SAML_GROUPS_ATTRIBUTE, [])
    else:
        groups = _first(attributes, GROUP_ATTRIBUTES)
    first_names = _first(attributes, FIRST_NAME_ATTRIBUTES)
    last_names = _first(attributes, LAST_NAME_ATTRIBUTES)
    identity = Identity(
        protocol=SAML, provider=settings.SSO_SAML_IDP_ENTITY_ID, subject=subject_value, email=email,
        first_name=first_names[0] if first_names else "", last_name=last_names[0] if last_names else "",
        groups=tuple(groups),
    )
    return identity, in_response_to
