# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""A request, addressed to an audience, to acknowledge one version of a document.

The A.5.1 / clause 7.3 evidence of communication and awareness. The audience is
resolved once, at launch, into write-once acknowledgement rows (RG-DOC-15). A
campaign is created with its name, its version and its due date, then completed
on its page, which asks for its audience before the launch (``COMPLETENESS``).
See docs/specs/m7-documents/acknowledgement-campaign.md.
"""

from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext, gettext_lazy as _
from simple_history.models import HistoricalRecords

from context.models.base import ScopedModel
from core.audience import AudienceCampaign
from documents.constants import (
    CAMPAIGN_CLOSED,
    CAMPAIGN_DRAFT,
    CAMPAIGN_RUNNING,
    REFERENCE_PREFIXES,
    VERSION_IN_FORCE,
    AcknowledgementStatus,
)
from core.completeness import Completeness, Requirement


def default_statement():
    return gettext("I have read and understood {title} version {label}, and I will comply with it.")


class AcknowledgementCampaign(ScopedModel, AudienceCampaign):
    REFERENCE_PREFIX = REFERENCE_PREFIXES["AcknowledgementCampaign"]
    LIFECYCLE_NAME = "acknowledgement_campaign"

    # The audience engine (core/audience.py).
    row_model = "documents.PolicyAcknowledgement"
    rows_accessor = "acknowledgements"
    status_choices = AcknowledgementStatus
    done_status = AcknowledgementStatus.ACKNOWLEDGED
    running_state = CAMPAIGN_RUNNING

    name = models.CharField(_("Name"), max_length=255)
    policy_version = models.ForeignKey(
        "documents.PolicyVersion", on_delete=models.PROTECT, related_name="campaigns",
        verbose_name=_("Version to acknowledge"),
    )
    message = models.TextField(_("Message"), blank=True, default="")
    statement = models.CharField(_("Statement"), max_length=500, default=default_statement)
    history = HistoricalRecords()

    # What a campaign needs before it is launched (core/completeness.py). The
    # page of the campaign lists what is missing while it is a draft.
    COMPLETENESS = Completeness(
        Requirement(
            "audience", _("choose the audience"),
            any_of=["audience_users", "audience_groups", "audience_roles"], section="audience",
        ),
        before=(CAMPAIGN_RUNNING,),
    )

    class Meta(ScopedModel.Meta):
        ordering = ["-created_at"]
        verbose_name = _("Acknowledgement campaign")
        verbose_name_plural = _("Acknowledgement campaigns")

    def __str__(self):
        return f"{self.reference} : {self.name}"

    def get_absolute_url(self):
        return reverse("documents:acknowledgementcampaign-detail", args=[self.pk])

    def adopt_document_audience(self):
        """A new campaign with no audience takes the roles its document is
        addressed to (``Policy.applies_to_roles``) : the page shows them, and
        they can be changed until the launch."""
        from core.lifecycle import linkable

        if self.has_audience():
            return
        roles = linkable(self.policy_version.policy.applies_to_roles.all())
        if roles.exists():
            self.audience_roles.set(roles)

    @property
    def workflow_perm_namespace(self):
        return "documents.acknowledgement"

    # --- Audience (RG-DOC-15, the engine) ---------------------------------

    def notify_requested(self, rows):
        from documents.notifications import notify_acknowledgement_requested

        notify_acknowledgement_requested(self, [r.user for r in rows])

    def statement_for(self):
        version = self.policy_version
        return (
            (self.statement or default_statement())
            .replace("{title}", version.policy.title)
            .replace("{label}", version.version_label)
        )

    # --- Lifecycle side effects (RG-DOC-14, -15, -18) ---------------------

    def transition_to(self, target, user=None, comment=None, *, enforce_permission=False, save=True):
        from core.lifecycle import DomainRefusalError, validate_transition

        lifecycle = self.get_lifecycle()
        current = self.workflow_state or lifecycle.initial_step.code
        validate_transition(lifecycle, current, target, instance=self, user=user, comment=comment, enforce_permission=False)
        with transaction.atomic():
            audience = None
            if current == CAMPAIGN_DRAFT and target == CAMPAIGN_RUNNING:
                if self.policy_version.workflow_state != VERSION_IN_FORCE:
                    raise DomainRefusalError(_("Only a version in force can be submitted for acknowledgement."))
                audience = list(self.resolve_audience())
                # A campaign that names nobody is refused by its completeness;
                # one whose users, groups and roles hold no active person, here.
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
