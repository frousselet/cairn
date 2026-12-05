# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""One addressee of a training campaign : a write-once evidence row.

The request to complete the course and, once given, the record of the
completion. A row leaves ``pending`` along one of four one-way paths
(completed, failed, excused, expired) and never changes again (RG-TRN-07).
Not a governed domain element : no lifecycle, no reference.
See docs/specs/m9-training/training-enrolment.md.
"""

import datetime

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from core.audience import AudienceRow
from training.constants import (
    CAMPAIGN_RUNNING,
    PRIOR_COMPLETION_DAYS,
    EnrolmentChannel,
    EnrolmentStatus,
)


class TrainingEnrolment(AudienceRow):
    immutable_message = _("An enrolment that has been completed, failed, excused or expired cannot change.")
    undeletable_message = _("Enrolments are kept as evidence and cannot be deleted.")
    not_pending_message = _("This enrolment is no longer pending.")

    scope_parent_lookup = "campaign__scopes"

    campaign = models.ForeignKey(
        "training.TrainingCampaign", on_delete=models.PROTECT, related_name="enrolments",
        verbose_name=_("Campaign"),
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="training_enrolments",
        verbose_name=_("User"),
    )
    status = models.CharField(
        _("Status"), max_length=20, choices=EnrolmentStatus.choices,
        default=EnrolmentStatus.PENDING, db_index=True,
    )
    completed_on = models.DateField(_("Completed on"), null=True, blank=True, editable=False)
    score = models.PositiveSmallIntegerField(
        _("Score"), null=True, blank=True, editable=False, validators=[MaxValueValidator(100)],
    )
    channel = models.CharField(
        _("Channel"), max_length=10, choices=EnrolmentChannel.choices, blank=True, default="", editable=False,
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="recorded_training_enrolments", verbose_name=_("Recorded by"), editable=False,
    )
    recorded_at = models.DateTimeField(_("Recorded at"), null=True, blank=True, editable=False)
    statement = models.CharField(_("Statement"), max_length=500, blank=True, default="", editable=False)
    import_file_name = models.CharField(_("Imported file"), max_length=255, blank=True, default="", editable=False)
    import_sha256 = models.CharField(_("Imported file SHA-256"), max_length=64, blank=True, default="", editable=False)
    excused_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="excused_training_enrolments", verbose_name=_("Excused by"), editable=False,
    )
    history = HistoricalRecords()

    class Meta:
        ordering = ["campaign", "user__last_name", "user__first_name"]
        verbose_name = _("Enrolment")
        verbose_name_plural = _("Enrolments")
        constraints = [
            models.UniqueConstraint(fields=["campaign", "user"], name="one_enrolment_per_user_and_campaign"),
        ]

    # --- Checks ------------------------------------------------------------

    def _check_open(self):
        from core.lifecycle import DomainRefusalError

        if not self.is_pending:
            raise DomainRefusalError(self.not_pending_message)
        if self.campaign.workflow_state != CAMPAIGN_RUNNING:
            raise DomainRefusalError(_("This campaign is not running."))

    def check_completed_on(self, completed_on):
        """RG-TRN-10 : not in the future, not long before the launch."""
        from core.lifecycle import DomainRefusalError

        if completed_on is None:
            raise DomainRefusalError(_("Give the completion date."))
        if completed_on > timezone.localdate():
            raise DomainRefusalError(_("The completion date cannot be in the future."))
        launched = self.campaign.launched_at
        earliest = (timezone.localtime(launched).date() if launched else timezone.localdate()) - datetime.timedelta(
            days=PRIOR_COMPLETION_DAYS
        )
        if completed_on < earliest:
            raise DomainRefusalError(
                _("The completion date cannot be more than %(days)d days before the launch of the campaign.")
                % {"days": PRIOR_COMPLETION_DAYS}
            )

    @staticmethod
    def check_score(score):
        from core.lifecycle import DomainRefusalError

        if score is not None and not (0 <= score <= 100):
            raise DomainRefusalError(_("The score is a percentage, from 0 to 100."))

    def outcome_for(self, score, result=None):
        """RG-TRN-09 : a score below the pass mark fails the row."""
        if result == EnrolmentStatus.FAILED:
            return EnrolmentStatus.FAILED
        pass_mark = self.campaign.course.pass_mark
        if pass_mark is not None and score is not None and score < pass_mark:
            return EnrolmentStatus.FAILED
        return EnrolmentStatus.COMPLETED

    # --- The one-way paths (RG-TRN-07 to -09, -13) --------------------------

    def complete(self, user, completed_on, score=None, channel=EnrolmentChannel.TRAINER, *, result=None,
                 import_file_name="", import_sha256=""):
        """Record a completion for the addressee (trainer, import, API, MCP)."""
        self._check_open()
        self.check_completed_on(completed_on)
        self.check_score(score)
        self.status = self.outcome_for(score, result)
        self.completed_on = completed_on
        self.score = score
        self.channel = channel
        self.recorded_by = user
        self.recorded_at = timezone.now()
        self.import_file_name = import_file_name[:255]
        self.import_sha256 = import_sha256
        self.save()

    def self_attest(self, user):
        """RG-TRN-08 : the addressee, and only them, when the course allows it."""
        from core.lifecycle import DomainRefusalError

        if user is None or user.pk != self.user_id:
            raise DomainRefusalError(_("Only the addressee can declare this training completed."))
        if not self.campaign.course.allows_self_attestation:
            raise DomainRefusalError(_("This course does not allow self-attestation."))
        self._check_open()
        self.status = EnrolmentStatus.COMPLETED
        self.completed_on = timezone.localdate()
        self.channel = EnrolmentChannel.SELF
        self.recorded_by = user
        self.recorded_at = timezone.now()
        self.statement = self.campaign.course.statement_for()[:500]
        self.save()

    @property
    def valid_until(self):
        """The last day this completion satisfies a competency; ``None`` when it
        never expires or the row is not completed."""
        if self.status != EnrolmentStatus.COMPLETED or self.completed_on is None:
            return None
        months = self.campaign.course.validity_months
        if not months:
            return None
        from documents.models.policy import add_months

        return add_months(self.completed_on, months)
