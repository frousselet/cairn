# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""From an asserted identity to an account, and the members of the mapped groups.

The account is the one that carries the identity (provider and subject). At a
first sign-in, when none does :

- an account with the same email is taken over only when
  ``SSO_LINK_EXISTING_USERS`` is on and that account carries no other
  identity (an identity provider that lets anyone set their own email would
  otherwise hand out other people's accounts);
- otherwise a new account is created when ``SSO_CREATE_USERS`` is on, with no
  usable password : the person signs in through the identity provider only;
- otherwise the sign-in is refused.

A group whose ``identity_provider_groups`` lists values is *mapped* : at each
sign-in through the identity provider, the person joins it when one of those
values is among their groups, and leaves it otherwise. The other groups are
left as an administrator set them.
"""

from dataclasses import dataclass, field

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from accounts.sso import EMAIL_TAKEN, NO_ACCOUNT, NO_EMAIL, UNAVAILABLE, SingleSignOnRefused


@dataclass
class SignIn:
    user: object
    created: bool = False
    linked: bool = False
    groups_added: list = field(default_factory=list)
    groups_removed: list = field(default_factory=list)


def _create(identity):
    User = get_user_model()
    try:
        validate_email(identity.email)
    except ValidationError:
        raise SingleSignOnRefused("invalid_email", NO_EMAIL, email=identity.email[:255]) from None
    user = User(
        email=identity.email,
        first_name=identity.first_name[:150],
        last_name=(identity.last_name or identity.email.split("@")[0])[:150],
        identity_provider=identity.provider[:255],
        external_id=identity.subject[:255],
    )
    user.set_unusable_password()
    user.save()
    return user


def sync_groups(user, values):
    """Set ``user`` in the mapped groups whose values meet ``values`` : the names added and removed."""
    from accounts.models import Group

    values = {str(value) for value in values}
    mapped = [group for group in Group.objects.all() if group.identity_provider_groups]
    member_of = set(user.custom_groups.filter(pk__in=[group.pk for group in mapped]).values_list("pk", flat=True))
    added, removed = [], []
    for group in mapped:
        belongs = bool(values & {str(value) for value in group.identity_provider_groups})
        if belongs and group.pk not in member_of:
            group.users.add(user)
            added.append(group.name)
        elif not belongs and group.pk in member_of:
            group.users.remove(user)
            removed.append(group.name)
    return added, removed


def account_for(identity):
    """The account of ``identity``, once created or linked as the settings allow, with its mapped groups set."""
    User = get_user_model()
    with transaction.atomic():
        sign_in = SignIn(user=User.objects.filter(
            identity_provider=identity.provider[:255], external_id=identity.subject[:255],
        ).first())
        if sign_in.user is None:
            if not identity.email:
                raise SingleSignOnRefused("no_email", NO_EMAIL)
            existing = User.objects.filter(email__iexact=identity.email).first()
            if existing is not None:
                if existing.external_id or not settings.SSO_LINK_EXISTING_USERS:
                    raise SingleSignOnRefused("email_already_used", EMAIL_TAKEN, email=existing.email)
                existing.identity_provider = identity.provider[:255]
                existing.external_id = identity.subject[:255]
                existing.save(update_fields=["identity_provider", "external_id", "updated_at"])
                sign_in.user, sign_in.linked = existing, True
            elif settings.SSO_CREATE_USERS:
                sign_in.user, sign_in.created = _create(identity), True
            else:
                raise SingleSignOnRefused("no_account", NO_ACCOUNT, email=identity.email[:255])
        user = sign_in.user
        # The lock after failed passwords is not checked : it guards the password,
        # which a sign-in through the identity provider does not use.
        if not user.is_active or user.is_robot:
            raise SingleSignOnRefused("account_unavailable", UNAVAILABLE, email=user.email)
        sign_in.groups_added, sign_in.groups_removed = sync_groups(user, identity.groups)
    return sign_in
