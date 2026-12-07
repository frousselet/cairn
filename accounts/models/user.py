# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.constants import LOCKOUT_DURATION_MINUTES, MAX_FAILED_ATTEMPTS, ThemePreference, UserType
from accounts.managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_type = models.CharField(
        _("User type"),
        max_length=10,
        choices=UserType.choices,
        default=UserType.HUMAN,
    )
    email = models.EmailField(_("Email address"), unique=True)
    first_name = models.CharField(_("First name"), max_length=150, blank=True, default="")
    last_name = models.CharField(_("Last name"), max_length=150)
    job_title = models.CharField(_("Job title"), max_length=255, blank=True, default="")
    department = models.CharField(_("Department"), max_length=255, blank=True, default="")
    phone = models.CharField(_("Phone"), max_length=50, blank=True, default="")
    avatar = models.TextField(_("Profile photo"), blank=True, default="")
    avatar_16 = models.TextField(_("Avatar 16×16"), blank=True, default="")
    avatar_32 = models.TextField(_("Avatar 32×32"), blank=True, default="")
    avatar_64 = models.TextField(_("Avatar 64×64"), blank=True, default="")
    language = models.CharField(
        _("Language"),
        max_length=10,
        choices=[("", _("Auto (browser)")), ("fr", "Français"), ("en", "English")],
        default="",
        blank=True,
    )
    timezone = models.CharField(
        _("Timezone"),
        max_length=50,
        default="Europe/Paris",
    )
    theme_preference = models.CharField(
        _("Display theme"),
        max_length=10,
        choices=ThemePreference.choices,
        default=ThemePreference.SYSTEM,
        help_text=_("Light, Dark, or System (follows the OS preference)."),
    )
    email_notifications = models.BooleanField(
        _("Email notifications"),
        default=True,
        help_text=_("Also receive in-app notifications by email."),
    )
    is_active = models.BooleanField(_("Active"), default=True)
    is_staff = models.BooleanField(_("Django admin access"), default=False)

    password_changed_at = models.DateTimeField(
        _("Last password change"),
        null=True,
        blank=True,
    )
    identity_provider = models.CharField(
        _("Identity provider"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("The issuer or entity ID of the provider the person signs in with, set at their first single sign-on."),
    )
    external_id = models.CharField(
        _("Identifier at the identity provider"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("The subject the identity provider names the person by. Never changes for a person."),
    )
    failed_login_attempts = models.PositiveIntegerField(
        _("Failed attempts"),
        default=0,
    )
    locked_until = models.DateTimeField(
        _("Locked until"),
        null=True,
        blank=True,
    )

    dismissed_helpers = models.JSONField(
        _("Dismissed helpers"),
        default=list,
        blank=True,
        help_text=_("List of help content keys dismissed by the user."),
    )
    dashboard_indicators = models.JSONField(
        _("Dashboard indicators"),
        default=list,
        blank=True,
        help_text=_("List of indicator IDs pinned to the dashboard (max 10)."),
    )
    dashboard_indicator_charts = models.JSONField(
        _("Indicator charts"),
        default=list,
        blank=True,
        help_text=_("List of indicator IDs whose sparkline is visible on the dashboard."),
    )
    table_preferences = models.JSONField(
        _("Table preferences"),
        default=dict,
        blank=True,
        help_text=_("Per-view sort preferences: {view_key: {sort, order}}."),
    )
    column_preferences = models.JSONField(
        _("Column preferences"),
        default=dict,
        blank=True,
        help_text=_("Per-view column layout: {view_key: {order: [...], hidden: [...]}}."),
    )
    collapsed_sections = models.JSONField(
        _("Collapsed sections"),
        default=list,
        blank=True,
        help_text=_("Keys of collapsible UI sections the user has collapsed (e.g. the dashboard's Today's actions card)."),
    )
    dashboard_layout = models.JSONField(
        _("Dashboard layout"),
        default=list,
        blank=True,
        help_text=_("Personal dashboard arrangement: ordered list of {id, size, visible} widget entries."),
    )
    last_seen_version = models.CharField(
        _("Last seen version"),
        max_length=20,
        blank=True,
        default="",
        help_text=_("App version last acknowledged by the user in the changelog popup."),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_users",
        verbose_name=_("Created by"),
    )
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated at"), auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["last_name"]

    class Meta:
        ordering = ["last_name", "first_name"]
        verbose_name = _("User")
        verbose_name_plural = _("Users")
        constraints = [
            # One account per identity : the identity provider and its subject
            # name a person, whatever their email becomes.
            models.UniqueConstraint(
                fields=["identity_provider", "external_id"],
                condition=~models.Q(external_id=""),
                name="unique_identity_at_provider",
            ),
        ]

    def __str__(self):
        return self.display_name

    @property
    def display_name(self):
        if self.user_type == UserType.ROBOT:
            return self.last_name or self.email
        full = f"{self.first_name} {self.last_name}".strip()
        return full or self.email

    @property
    def signs_in_with_sso(self):
        return bool(self.external_id)

    @property
    def is_robot(self):
        return self.user_type == UserType.ROBOT

    @property
    def is_locked(self):
        if self.locked_until and self.locked_until > timezone.now():
            return True
        return False

    def lock_account(self):
        from datetime import timedelta

        self.locked_until = timezone.now() + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
        self.save(update_fields=["locked_until"])

    def reset_failed_attempts(self):
        self.failed_login_attempts = 0
        self.locked_until = None
        self.save(update_fields=["failed_login_attempts", "locked_until"])

    def increment_failed_attempts(self):
        self.failed_login_attempts += 1
        if self.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            self.lock_account()
        else:
            self.save(update_fields=["failed_login_attempts"])

    def get_allowed_scope_ids(self):
        """Return set of allowed scope IDs, or None if unrestricted."""
        from accounts.backends import GroupPermissionBackend

        return GroupPermissionBackend.get_allowed_scope_ids(self)
