# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""RP-03 : the last passwords are kept as hashes and cannot be set again."""

import pytest
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from django.utils import translation

from accounts.forms import ActivationSetPasswordForm, PasswordChangeForm
from accounts.models import PasswordHistory
from accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

HISTORY = [{"NAME": "accounts.validators.PasswordHistoryValidator", "OPTIONS": {"history": 3}}]
PASSWORDS = ["Alpha-Pass-0001", "Bravo-Pass-0002", "Charlie-Pass-03", "Delta-Pass-0004"]


def _set(user, password):
    user.set_password(password)
    user.save()


@pytest.fixture
def history():
    with override_settings(AUTH_PASSWORD_VALIDATORS=HISTORY):
        password_validation.get_default_password_validators.cache_clear()
        yield
    password_validation.get_default_password_validators.cache_clear()


@pytest.fixture
def user(history):
    return UserFactory(password=PASSWORDS[0])


class TestRecording:
    def test_each_password_set_is_recorded_as_its_hash(self, user):
        _set(user, PASSWORDS[1])
        hashes = list(PasswordHistory.objects.filter(user=user).values_list("password", flat=True))
        assert len(hashes) == 2
        assert hashes[0] == user.password
        assert all(PASSWORDS[1] not in value and PASSWORDS[0] not in value for value in hashes)

    def test_only_the_last_ones_are_kept(self, user):
        for password in PASSWORDS[1:]:
            _set(user, password)
        assert PasswordHistory.objects.filter(user=user).count() == 3

    def test_an_unusable_password_is_not_recorded(self, history):
        user = UserFactory(password=None)
        assert not PasswordHistory.objects.filter(user=user).exists()

    def test_nothing_is_recorded_when_the_rule_is_off(self):
        with override_settings(AUTH_PASSWORD_VALIDATORS=[]):
            password_validation.get_default_password_validators.cache_clear()
            user = UserFactory(password=PASSWORDS[0])
        password_validation.get_default_password_validators.cache_clear()
        assert not PasswordHistory.objects.filter(user=user).exists()

    def test_the_history_goes_with_the_account(self, user):
        user.delete()
        assert not PasswordHistory.objects.exists()


class TestValidation:
    def test_the_current_password_is_refused(self, user):
        with pytest.raises(ValidationError) as caught:
            password_validation.validate_password(PASSWORDS[0], user)
        assert caught.value.error_list[0].code == "password_reused"

    def test_a_recent_password_is_refused(self, user):
        _set(user, PASSWORDS[1])
        _set(user, PASSWORDS[2])
        with pytest.raises(ValidationError):
            password_validation.validate_password(PASSWORDS[0], user)

    def test_a_password_older_than_the_history_is_accepted(self, user):
        for password in PASSWORDS[1:]:
            _set(user, password)
        password_validation.validate_password(PASSWORDS[0], user)

    def test_a_new_password_is_accepted(self, user):
        password_validation.validate_password("Echo-Pass-000005", user)

    def test_an_account_without_history_still_refuses_its_current_password(self, user):
        PasswordHistory.objects.all().delete()
        with pytest.raises(ValidationError):
            password_validation.validate_password(PASSWORDS[0], user)

    def test_the_password_already_set_on_the_instance_is_not_compared_with_itself(self, user):
        user.set_password("Echo-Pass-000005")
        password_validation.validate_password("Echo-Pass-000005", user)

    def test_a_creation_has_nothing_to_compare_with(self, history):
        password_validation.validate_password(PASSWORDS[0], None)

    def test_the_message_is_translated(self, user):
        with translation.override("fr"), pytest.raises(ValidationError) as caught:
            password_validation.validate_password(PASSWORDS[0], user)
        assert "3 derniers" in caught.value.messages[0]


class TestSurfaces:
    def test_the_change_form_refuses_a_recent_password(self, user):
        form = PasswordChangeForm(user, data={
            "old_password": PASSWORDS[0], "new_password1": PASSWORDS[0], "new_password2": PASSWORDS[0],
        })
        assert not form.is_valid()
        assert "new_password2" in form.errors

    def test_the_change_page_records_the_new_password(self, user, client):
        client.force_login(user)
        response = client.post(reverse("accounts:password-change"), {
            "old_password": PASSWORDS[0], "new_password1": PASSWORDS[1], "new_password2": PASSWORDS[1],
        })
        assert response.status_code == 302
        assert PasswordHistory.objects.filter(user=user).count() == 2

    def test_the_activation_form_refuses_a_recent_password(self, user):
        form = ActivationSetPasswordForm(user, data={"new_password1": PASSWORDS[0], "new_password2": PASSWORDS[0]})
        assert not form.is_valid()


def test_the_rule_ships_on_by_default():
    from core import settings as defaults

    entries = [entry for entry in defaults.AUTH_PASSWORD_VALIDATORS
               if entry["NAME"] == "accounts.validators.PasswordHistoryValidator"]
    assert entries == [{"NAME": "accounts.validators.PasswordHistoryValidator", "OPTIONS": {"history": 5}}]
