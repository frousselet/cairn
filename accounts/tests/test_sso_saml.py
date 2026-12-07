# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Single sign-on with SAML 2.0, against responses the test signs as the identity provider."""

import base64
import copy
import zlib
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from django.test import Client
from django.urls import reverse
from lxml import etree
from signxml import CanonicalizationMethod, DigestAlgorithm, SignatureMethod, XMLSigner, methods

from accounts.constants import AccessEventType
from accounts.models import AccessLog, SingleSignOnRequest, User
from accounts.sso import pending, saml
from accounts.tests.factories import GroupFactory

pytestmark = pytest.mark.django_db

IDP = "https://sts.acme.example/adfs/services/trust"
SSO_URL = "https://sts.acme.example/adfs/ls/"
ACS = "http://testserver/accounts/sso/saml/acs/"
SP = "http://testserver/accounts/sso/saml/metadata/"
P, A = saml.PROTOCOL, saml.ASSERTION


def _key_and_certificate(name):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=365)).sign(key, hashes.SHA256())
    )
    return key, certificate


IDP_KEY, IDP_CERTIFICATE = _key_and_certificate("ADFS Signing - sts.acme.example")
OTHER_KEY, OTHER_CERTIFICATE = _key_and_certificate("Someone else")


def _pem(certificate):
    return certificate.public_bytes(serialization.Encoding.PEM).decode()


def _sign(element, key=IDP_KEY, certificate=IDP_CERTIFICATE):
    signer = XMLSigner(
        method=methods.enveloped, signature_algorithm=SignatureMethod.RSA_SHA256,
        digest_algorithm=DigestAlgorithm.SHA256, c14n_algorithm=CanonicalizationMethod.EXCLUSIVE_XML_CANONICALIZATION_1_0,
    )
    key_pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
    return signer.sign(element, key=key_pem, cert=_pem(certificate), reference_uri=element.get("ID"))


def _q(namespace, tag):
    return f"{{{namespace}}}{tag}"


def _time(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%f0Z")


def assertion(request_id, *, name_id="S-1-5-21-ada", name_format=saml.PERSISTENT, recipient=ACS, audience=SP,
              issuer=IDP, lifetime=timedelta(minutes=5), attributes=None, assertion_id="_a1"):
    now = datetime.now(UTC)
    root = etree.Element(_q(A, "Assertion"), nsmap={"saml": A}, ID=assertion_id, Version="2.0",
                         IssueInstant=_time(now))
    etree.SubElement(root, _q(A, "Issuer")).text = issuer
    subject = etree.SubElement(root, _q(A, "Subject"))
    etree.SubElement(subject, _q(A, "NameID"), Format=name_format).text = name_id
    confirmation = etree.SubElement(subject, _q(A, "SubjectConfirmation"), Method=saml.BEARER)
    data = {"Recipient": recipient, "NotOnOrAfter": _time(now + lifetime)}
    if request_id:
        data["InResponseTo"] = request_id
    etree.SubElement(confirmation, _q(A, "SubjectConfirmationData"), **data)
    conditions = etree.SubElement(root, _q(A, "Conditions"), NotBefore=_time(now - timedelta(minutes=1)),
                                  NotOnOrAfter=_time(now + lifetime))
    etree.SubElement(etree.SubElement(conditions, _q(A, "AudienceRestriction")), _q(A, "Audience")).text = audience
    statement = etree.SubElement(root, _q(A, "AttributeStatement"))
    attributes = {
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress": ["ada@acme.example"],
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/givenname": ["Ada"],
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/surname": ["Lovelace"],
        "http://schemas.xmlsoap.org/claims/Group": ["GRC Auditors", "Staff"],
    } if attributes is None else attributes
    for name, values in attributes.items():
        attribute = etree.SubElement(statement, _q(A, "Attribute"), Name=name)
        for value in values:
            etree.SubElement(attribute, _q(A, "AttributeValue")).text = value
    return root


def response(request_id, content, *, status=saml.SUCCESS, destination=ACS):
    root = etree.Element(_q(P, "Response"), nsmap={"samlp": P, "saml": A}, ID="_r1", Version="2.0",
                         IssueInstant=_time(datetime.now(UTC)), Destination=destination)
    if request_id:
        root.set("InResponseTo", request_id)
    etree.SubElement(root, _q(A, "Issuer")).text = IDP
    etree.SubElement(etree.SubElement(root, _q(P, "Status")), _q(P, "StatusCode"), Value=status)
    root.append(content)
    return root


def encoded(element):
    return base64.b64encode(etree.tostring(element)).decode()


@pytest.fixture
def idp(settings):
    settings.SSO_SAML_IDP_ENTITY_ID = IDP
    settings.SSO_SAML_IDP_SSO_URL = SSO_URL
    settings.SSO_SAML_IDP_CERTIFICATE = _pem(IDP_CERTIFICATE)
    settings.SSO_SAML_SP_ENTITY_ID = ""
    settings.SSO_CREATE_USERS = True
    settings.SITE_URL = ""


def _leave(client, next_url=""):
    reply = client.get(reverse("accounts:sso-saml-login"), {"next": next_url} if next_url else {})
    assert reply.status_code == 302
    return reply, SingleSignOnRequest.objects.get().key


def _post(client, document):
    return client.post(reverse("accounts:sso-saml-acs"), {"SAMLResponse": document})


def _refusal():
    return AccessLog.objects.get(event_type=AccessEventType.SSO_LOGIN_FAILED).metadata["reason"]


class TestLeaving:
    def test_the_request_goes_by_redirect_to_the_identity_provider(self, client, idp, settings):
        settings.SESSION_COOKIE_SECURE = True
        reply, request_id = _leave(client)
        assert reply["Location"].startswith(SSO_URL + "?SAMLRequest=")
        raw = base64.b64decode(parse_qs(urlparse(reply["Location"]).query)["SAMLRequest"][0])
        request = etree.fromstring(zlib.decompress(raw, -15))
        assert request.tag == _q(P, "AuthnRequest")
        assert request.get("ID") == request_id
        assert request.get("AssertionConsumerServiceURL") == ACS.replace("http://", "http://")
        assert request.get("Destination") == SSO_URL
        assert request.findtext(_q(A, "Issuer")) == SP
        cookie = reply.cookies[pending.COOKIE_NAME]
        # The answer is a cross-site POST : only a SameSite=None cookie follows it.
        assert cookie["samesite"] == "None" and cookie["secure"] and cookie["httponly"]

    def test_the_metadata_names_this_service_provider(self, client, idp):
        reply = client.get(reverse("accounts:sso-saml-metadata"))
        assert reply["Content-Type"] == "application/samlmetadata+xml"
        root = etree.fromstring(reply.content)
        assert root.get("entityID") == SP
        acs = root.find(f".//{_q(saml.METADATA, 'AssertionConsumerService')}")
        assert acs.get("Location") == ACS and acs.get("Binding") == saml.POST_BINDING

    def test_an_entity_id_set_by_the_operator_is_used(self, client, idp, settings):
        settings.SSO_SAML_SP_ENTITY_ID = "urn:acme:cairn"
        root = etree.fromstring(client.get(reverse("accounts:sso-saml-metadata")).content)
        assert root.get("entityID") == "urn:acme:cairn"


class TestSigningIn:
    def test_a_signed_assertion_creates_the_account_and_maps_the_groups(self, client, idp):
        auditors = GroupFactory(name="Auditors", identity_provider_groups=["GRC Auditors"])
        _, request_id = _leave(client, next_url="/compliance/")
        reply = _post(client, encoded(response(request_id, _sign(assertion(request_id)))))
        assert reply.status_code == 302 and reply["Location"] == "/compliance/"
        user = User.objects.get(email="ada@acme.example")
        assert (user.identity_provider, user.external_id) == (IDP, "S-1-5-21-ada")
        assert (user.first_name, user.last_name) == ("Ada", "Lovelace")
        assert list(user.custom_groups.all()) == [auditors]
        assert AccessLog.objects.get(event_type=AccessEventType.LOGIN_SUCCESS).metadata["method"] == "saml"
        assert not SingleSignOnRequest.objects.exists()

    def test_a_signed_response_is_accepted(self, client, idp):
        _, request_id = _leave(client)
        signed = _sign(response(request_id, assertion(request_id)))
        assert _post(client, encoded(signed))["Location"] == "/"

    def test_the_email_may_be_the_name_identifier(self, client, idp):
        _, request_id = _leave(client)
        content = assertion(request_id, name_id="ada@acme.example", name_format=saml.EMAIL_FORMAT, attributes={})
        assert _post(client, encoded(response(request_id, _sign(content))))["Location"] == "/"
        assert User.objects.get(external_id="ada@acme.example").email == "ada@acme.example"

    def test_a_certificate_rollover_accepts_either_certificate(self, client, idp, settings):
        bodies = [base64.b64encode(c.public_bytes(serialization.Encoding.DER)).decode()
                  for c in (OTHER_CERTIFICATE, IDP_CERTIFICATE)]
        settings.SSO_SAML_IDP_CERTIFICATE = ",".join(bodies)
        _, request_id = _leave(client)
        assert _post(client, encoded(response(request_id, _sign(assertion(request_id)))))["Location"] == "/"


class TestRefused:
    def _refused(self, client, document, reason):
        reply = _post(client, document)
        assert reply.status_code == 302 and reply["Location"] == reverse("accounts:login")
        assert not User.objects.filter(email="ada@acme.example").exists()
        assert _refusal() == reason

    def test_an_unsigned_assertion(self, client, idp):
        _, request_id = _leave(client)
        self._refused(client, encoded(response(request_id, assertion(request_id))), "signature_not_verified")

    def test_an_assertion_changed_after_signing(self, client, idp):
        _, request_id = _leave(client)
        signed = _sign(assertion(request_id))
        signed.find(f"{_q(A, 'Subject')}/{_q(A, 'NameID')}").text = "S-1-5-21-admin"
        self._refused(client, encoded(response(request_id, signed)), "signature_not_verified")

    def test_an_assertion_signed_by_someone_else(self, client, idp):
        _, request_id = _leave(client)
        signed = _sign(assertion(request_id), OTHER_KEY, OTHER_CERTIFICATE)
        self._refused(client, encoded(response(request_id, signed)), "signature_not_verified")

    def test_an_assertion_for_another_service_provider(self, client, idp):
        _, request_id = _leave(client)
        signed = _sign(assertion(request_id, audience="https://other-app.example/"))
        self._refused(client, encoded(response(request_id, signed)), "assertion_for_another_audience")

    def test_an_assertion_for_another_address(self, client, idp):
        _, request_id = _leave(client)
        signed = _sign(assertion(request_id, recipient="https://other-app.example/acs"))
        self._refused(client, encoded(response(request_id, signed)), "no_valid_bearer_confirmation")

    def test_an_expired_assertion(self, client, idp):
        _, request_id = _leave(client)
        signed = _sign(assertion(request_id, lifetime=timedelta(minutes=-5)))
        self._refused(client, encoded(response(request_id, signed)), "no_valid_bearer_confirmation")

    def test_an_assertion_of_another_issuer(self, client, idp):
        _, request_id = _leave(client)
        signed = _sign(assertion(request_id, issuer="https://evil.example/"))
        self._refused(client, encoded(response(request_id, signed)), "assertion_of_another_issuer")

    def test_an_answer_nobody_asked_for(self, client, idp):
        _leave(client)
        signed = _sign(assertion(None))
        self._refused(client, encoded(response(None, signed)), "no_valid_bearer_confirmation")

    def test_an_answer_to_the_request_of_another_browser(self, client, idp):
        _, request_id = _leave(client)
        document = encoded(response(request_id, _sign(assertion(request_id))))
        self._refused(Client(), document, "no_request_in_this_browser")
        # The browser that left can still use it.
        assert _post(client, document)["Location"] == "/"

    def test_an_answer_used_twice(self, client, idp):
        _, request_id = _leave(client)
        document = encoded(response(request_id, _sign(assertion(request_id))))
        cookie = client.cookies[pending.COOKIE_NAME].value
        assert _post(client, document)["Location"] == "/"
        client.logout()
        client.cookies[pending.COOKIE_NAME] = cookie
        assert _post(client, document)["Location"] == reverse("accounts:login")
        assert _refusal() == "unknown_or_expired_request"

    def test_a_failure_status(self, client, idp):
        _, request_id = _leave(client)
        failed = response(request_id, _sign(assertion(request_id)), status="urn:oasis:names:tc:SAML:2.0:status:Responder")
        self._refused(client, encoded(failed), "identity_provider_status_not_success")

    def test_a_signed_response_for_another_destination(self, client, idp):
        _, request_id = _leave(client)
        signed = _sign(response(request_id, assertion(request_id), destination="https://other-app.example/acs"))
        self._refused(client, encoded(signed), "response_for_another_destination")

    def test_a_transient_identifier(self, client, idp):
        _, request_id = _leave(client)
        signed = _sign(assertion(request_id, name_format=saml.TRANSIENT))
        self._refused(client, encoded(response(request_id, signed)), "transient_name_id")

    def test_an_encrypted_assertion(self, client, idp):
        _, request_id = _leave(client)
        encrypted = etree.Element(_q(A, "EncryptedAssertion"))
        self._refused(client, encoded(response(request_id, encrypted)), "encrypted_assertion")

    def test_a_document_type_declaration(self, client, idp):
        _, request_id = _leave(client)
        body = etree.tostring(response(request_id, _sign(assertion(request_id))))
        document = b'<!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>' + body
        self._refused(client, base64.b64encode(document).decode(), "response_with_document_type")

    def test_not_base64(self, client, idp):
        _leave(client)
        self._refused(client, "<samlp:Response/>", "response_not_base64")


def _wrapped_inside(request_id, genuine, forged):
    signature = genuine.find(_q(saml.SIGNATURE, "Signature"))
    forged.insert(1, copy.deepcopy(signature))
    wrapper = etree.SubElement(signature.getparent(), _q(P, "Extensions"))
    wrapper.append(copy.deepcopy(genuine))
    document = response(request_id, forged)
    document.find(_q(A, "Assertion")).append(wrapper)
    return document


def _wrapped_beside(request_id, genuine, forged):
    forged.insert(1, copy.deepcopy(genuine.find(_q(saml.SIGNATURE, "Signature"))))
    document = response(request_id, forged)
    extensions = etree.Element(_q(P, "Extensions"))
    extensions.append(genuine)
    document.insert(1, extensions)
    return document


@pytest.mark.parametrize("wrap", [_wrapped_inside, _wrapped_beside])
def test_a_signature_moved_onto_a_forged_assertion_is_refused(client, idp, wrap):
    """Signature wrapping : the genuine signed assertion travels beside or inside a forged one.

    A check that only asked whether *a* signature verifies would read the
    forged subject.
    """
    _, request_id = _leave(client)
    forged = assertion(request_id, name_id="S-1-5-21-admin", assertion_id="_forged",
                       attributes={"email": ["admin@acme.example"]})
    reply = _post(client, encoded(wrap(request_id, _sign(assertion(request_id)), forged)))
    assert reply["Location"] == reverse("accounts:login")
    assert not User.objects.exists()
    assert _refusal() == "signature_not_verified"
