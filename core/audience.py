# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The audience engine : a campaign that asks a defined audience to do something.

Two abstract models shared by the acknowledgement campaigns of the documents
module (RG-DOC-15 to RG-DOC-19) and the training campaigns (RG-TRN-05 to
RG-TRN-11). The audience (users, groups, roles) is resolved once, at launch,
into one write-once evidence row per person; newcomers are added on demand;
the completion rate is done / (all - excused). No table of its own.
See docs/specs/m9-training/audience-engine.md.
"""

import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext, gettext_lazy as _

ROW_PENDING = "pending"
ROW_EXCUSED = "excused"
ROW_EXPIRED = "expired"


class AudienceCampaign(models.Model):
    """What every audience campaign holds and does.

    The concrete model sets ``row_model`` (an ``AudienceRow`` subclass, as a
    lazy ``"app_label.Model"`` string), ``rows_accessor`` (the reverse name of
    its rows), ``status_choices`` (the rows' status enum), ``done_status`` and
    ``running_state``, and implements ``notify_requested(rows)``.
    """

    row_model = None
    rows_accessor = None
    status_choices = None
    done_status = None
    excused_status = ROW_EXCUSED
    running_state = "running"

    due_date = models.DateField(_("Due date"))
    launched_at = models.DateTimeField(_("Launched at"), null=True, blank=True, editable=False)
    closed_at = models.DateTimeField(_("Closed at"), null=True, blank=True, editable=False)
    audience_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="%(app_label)s_%(class)s_audience",
        verbose_name=_("Users"),
    )
    audience_groups = models.ManyToManyField(
        "accounts.Group", blank=True, related_name="%(app_label)s_%(class)s_audience", verbose_name=_("Groups"),
    )
    audience_roles = models.ManyToManyField(
        "context.Role", blank=True, related_name="%(app_label)s_%(class)s_audience", verbose_name=_("Roles"),
    )

    class Meta:
        abstract = True

    # --- Audience ----------------------------------------------------------

    @property
    def rows(self):
        return getattr(self, self.rows_accessor)

    def get_row_model(self):
        from django.apps import apps

        return apps.get_model(self.row_model)

    def has_audience(self):
        """Whether somebody is named : users, groups or roles."""
        return (
            self.audience_users.exists() or self.audience_groups.exists() or self.audience_roles.exists()
        )

    def resolve_audience(self):
        """Active users named, members of the groups, assignees of the roles."""
        User = get_user_model()
        ids = set(self.audience_users.values_list("pk", flat=True))
        for group in self.audience_groups.all():
            ids |= set(group.users.values_list("pk", flat=True))
        for role in self.audience_roles.all():
            ids |= set(role.assigned_users.values_list("pk", flat=True))
        return User.objects.filter(pk__in=ids, is_active=True)

    def create_rows(self, users):
        """One row per user not already present, each with its own history."""
        from simple_history.utils import bulk_create_with_history

        row_model = self.get_row_model()
        existing = set(self.rows.values_list("user_id", flat=True))
        rows = [row_model(campaign=self, user=u) for u in users if u.pk not in existing]
        bulk_create_with_history(rows, row_model)
        return rows

    def notify_requested(self, rows):
        """Tell the addressees of ``rows`` what is asked of them."""
        raise NotImplementedError

    def add_newcomers(self, user):
        """Re-resolve the audience of a running campaign and add the missing rows."""
        from core.lifecycle import DomainRefusalError

        if self.workflow_state != self.running_state:
            raise DomainRefusalError(_("Newcomers can only be added to a running campaign."))
        rows = self.create_rows(self.resolve_audience())
        if rows:
            self._change_reason = gettext("%(n)d newcomers added") % {"n": len(rows)}
            self.save()
            self.notify_requested(rows)
        return rows

    def launch_rows(self, audience):
        """At launch : create the rows of the resolved audience and notify them."""
        rows = self.create_rows(audience)
        self.notify_requested(rows)
        return rows

    def expire_pending_rows(self):
        """At closing : every pending row expires. One save per row (not a bulk
        update) so each expiry is in the row's history."""
        for row in self.rows.filter(status=ROW_PENDING):
            row.expire()

    # --- Progress ----------------------------------------------------------

    @property
    def counts(self):
        data = {s.value: 0 for s in self.status_choices}
        for row in self.rows.values("status").annotate(n=models.Count("pk")):
            data[row["status"]] = row["n"]
        data["total"] = sum(data.values())
        return data

    @property
    def completion_rate(self):
        c = self.counts
        denominator = c["total"] - c[self.excused_status]
        return round(100 * c[self.done_status] / denominator) if denominator else 0

    @property
    def is_overdue(self):
        return self.workflow_state == self.running_state and self.due_date < timezone.localdate()


class AudienceRow(models.Model):
    """One addressee of an audience campaign : a write-once evidence row.

    The concrete model declares ``campaign`` (reverse name ``rows_accessor``),
    ``status`` (with its choices, ``pending`` as default) and may override
    ``user`` and ``excused_by`` to keep its own related names. Once a row has
    left ``pending``, nothing about it changes, and it is never deleted.
    """

    immutable_message = _("This row has left pending and cannot change.")
    undeletable_message = _("These rows are kept as evidence and cannot be deleted.")
    not_pending_message = _("This row is no longer pending.")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="%(app_label)s_%(class)s_rows",
        verbose_name=_("User"),
    )
    requested_at = models.DateTimeField(_("Requested at"), auto_now_add=True)
    excused_at = models.DateTimeField(_("Excused at"), null=True, blank=True, editable=False)
    excused_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="excused_%(app_label)s_%(class)s_rows", verbose_name=_("Excused by"), editable=False,
    )
    excuse_reason = models.TextField(_("Excuse reason"), blank=True, default="")
    last_reminded_at = models.DateTimeField(_("Last reminded at"), null=True, blank=True, editable=False)

    class Meta:
        abstract = True

    def __str__(self):
        return f"{self.campaign.reference} : {self.user}"

    @property
    def is_pending(self):
        return self.status == ROW_PENDING

    def save(self, *args, **kwargs):
        # Once a row has left `pending`, nothing about it changes.
        # `last_reminded_at` is the only field the system may still touch, and
        # only while pending.
        if not self._state.adding:
            stored = type(self).objects.filter(pk=self.pk).values_list("status", flat=True).first()
            if stored is not None and stored != ROW_PENDING:
                raise ValidationError(self.immutable_message)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(self.undeletable_message)

    def excuse(self, user, reason):
        """Excuse a pending row (leaver, long absence) with a reason."""
        from core.lifecycle import DomainRefusalError

        if not self.is_pending:
            raise DomainRefusalError(self.not_pending_message)
        if not (reason or "").strip():
            raise DomainRefusalError(_("Give the reason for excusing this person."))
        self.status = ROW_EXCUSED
        self.excused_at = timezone.now()
        self.excused_by = user
        self.excuse_reason = reason.strip()
        self.save()

    def expire(self):
        """The campaign closed : a pending row becomes expired."""
        if self.is_pending:
            self.status = ROW_EXPIRED
            self.save()
