# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""One course delivered to a defined audience by a due date.

Built on the shared audience engine (core/audience.py) : the audience is
resolved once, at launch, into write-once enrolments (RG-TRN-05). A campaign is
created with its name, its course, its due date and its audience, then
completed on its page (``COMPLETENESS``).
See docs/specs/m9-training/training-campaign.md.
"""

from django.conf import settings
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from context.models.base import ScopedModel
from core.audience import AudienceCampaign
from core.completeness import Completeness, Requirement
from training.constants import (
    CAMPAIGN_CLOSED,
    CAMPAIGN_DRAFT,
    CAMPAIGN_RUNNING,
    CATALOGUE_ACTIVE,
    REFERENCE_PREFIXES,
    EnrolmentStatus,
)


class TrainingCampaign(ScopedModel, AudienceCampaign):
    REFERENCE_PREFIX = REFERENCE_PREFIXES["TrainingCampaign"]
    LIFECYCLE_NAME = "training_campaign"

    # The audience engine (core/audience.py).
    row_model = "training.TrainingEnrolment"
    rows_accessor = "enrolments"
    status_choices = EnrolmentStatus
    done_status = EnrolmentStatus.COMPLETED
    running_state = CAMPAIGN_RUNNING

    name = models.CharField(_("Name"), max_length=255)
    course = models.ForeignKey(
        "training.TrainingCourse", on_delete=models.PROTECT, related_name="campaigns",
        verbose_name=_("Training course"),
    )
    message = models.TextField(_("Message"), blank=True, default="")
    session_date = models.DateTimeField(_("Session start"), null=True, blank=True)
    session_end = models.DateTimeField(_("Session end"), null=True, blank=True)
    location = models.CharField(_("Location"), max_length=500, blank=True, default="")
    trainer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="trained_campaigns", verbose_name=_("Trainer"),
    )
    history = HistoricalRecords()

    COMPLETENESS = Completeness(
        Requirement(
            "audience", _("choose the audience"),
            any_of=["audience_users", "audience_groups", "audience_roles"], section="audience",
        ),
        Requirement("trainer", _("assign a trainer"), fields=["trainer"], section="session", blocking=False),
        before=(CAMPAIGN_RUNNING,),
    )

    class Meta(ScopedModel.Meta):
        ordering = ["-created_at"]
        verbose_name = _("Training campaign")
        verbose_name_plural = _("Training campaigns")

    def __str__(self):
        return f"{self.reference} : {self.name}"

    def get_absolute_url(self):
        return reverse("training:campaign-detail", args=[self.pk])

    @property
    def workflow_perm_namespace(self):
        return "training.campaign"

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()
        if self.session_date and self.session_end and self.session_end < self.session_date:
            raise ValidationError({"session_end": _("The session cannot end before it starts.")})

    def adopt_course_scopes(self):
        """RG-TRN-18 : a new campaign with no scope takes its course's."""
        if not self.scopes.exists():
            self.scopes.set(self.course.scopes.all())

    def notify_requested(self, rows):
        from training.notifications import notify_training_requested

        notify_training_requested(self, [r.user for r in rows])

    # --- Lifecycle side effects (RG-TRN-05, -06, -11) ---------------------

    def transition_to(self, target, user=None, comment=None, *, enforce_permission=False, save=True):
        from core.lifecycle import DomainRefusalError, validate_transition

        lifecycle = self.get_lifecycle()
        current = self.workflow_state or lifecycle.initial_step.code
        validate_transition(lifecycle, current, target, instance=self, user=user, comment=comment, enforce_permission=False)
        with transaction.atomic():
            audience = None
            if current == CAMPAIGN_DRAFT and target == CAMPAIGN_RUNNING:
                if self.course.workflow_state != CATALOGUE_ACTIVE:
                    raise DomainRefusalError(_("Only an active course can be delivered by a campaign."))
                audience = list(self.resolve_audience())
                if not audience and self.has_audience():
                    raise DomainRefusalError(_("Nobody in the audience is active : its users, groups and roles "
                                               "hold no active person."))
                if self.due_date < timezone.localdate():
                    raise DomainRefusalError(_("The due date is already past."))
                self.launched_at = timezone.now()
            if target == CAMPAIGN_CLOSED:
                self.closed_at = timezone.now()
            result = super().transition_to(target, user, comment=comment, enforce_permission=enforce_permission, save=save)
            if audience is not None:
                self.launch_rows(audience)
            if target == CAMPAIGN_CLOSED:
                self.expire_pending_rows()
        return result
