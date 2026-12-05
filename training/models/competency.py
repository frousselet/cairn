# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""A competence the organisation requires (ISO/IEC 27001:2022 clause 7.2 a).

Required for the members of its roles and groups, satisfied by a valid
completion of any of its courses (RG-TRN-03). The matrix is derived from it,
never stored (RG-TRN-14). A competency is created with its name, its roles and
groups, its courses and its owner, then completed on its page, which refuses
the activation while no course satisfies it (``COMPLETENESS``).
See docs/specs/m9-training/competency.md.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from context.models.base import ScopedModel
from core.completeness import Completeness, Requirement
from training.constants import CATALOGUE_ACTIVE, REFERENCE_PREFIXES


class Competency(ScopedModel):
    REFERENCE_PREFIX = REFERENCE_PREFIXES["Competency"]
    LIFECYCLE_NAME = "competency"

    name = models.CharField(_("Name"), max_length=255)
    description = models.TextField(_("Description"), blank=True, default="")
    required_for_roles = models.ManyToManyField(
        "context.Role", blank=True, related_name="required_competencies", verbose_name=_("Required for roles"),
    )
    required_for_groups = models.ManyToManyField(
        "accounts.Group", blank=True, related_name="required_competencies",
        verbose_name=_("Required for groups"),
    )
    satisfied_by = models.ManyToManyField(
        "training.TrainingCourse", blank=True, related_name="competencies", verbose_name=_("Satisfied by"),
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="owned_competencies", verbose_name=_("Owner"),
    )
    history = HistoricalRecords()

    COMPLETENESS = Completeness(
        # RG-TRN-03 : a competency with no satisfying course cannot be activated.
        Requirement("courses", _("choose the courses"), fields=["satisfied_by"], section="courses"),
        Requirement(
            "holders", _("choose the roles or groups"),
            any_of=["required_for_roles", "required_for_groups"], section="holders",
        ),
        Requirement("owner", _("assign an owner"), fields=["owner"], section="general", blocking=False),
        Requirement(
            "description", _("describe the competency"), fields=["description"], section="general",
            blocking=False,
        ),
        before=(CATALOGUE_ACTIVE,),
    )

    class Meta(ScopedModel.Meta):
        ordering = ["reference"]
        verbose_name = _("Competency")
        verbose_name_plural = _("Competencies")

    def __str__(self):
        return f"{self.reference} : {self.name}"

    def get_absolute_url(self):
        return reverse("training:competency-detail", args=[self.pk])

    @property
    def workflow_perm_namespace(self):
        return "training.competency"

    # --- Derived (RG-TRN-03, -14, -15) -----------------------------------

    def required_user_ids(self):
        ids = set()
        for role in self.required_for_roles.all():
            ids |= set(role.assigned_users.values_list("pk", flat=True))
        for group in self.required_for_groups.all():
            ids |= set(group.users.values_list("pk", flat=True))
        return ids

    def required_users(self):
        """RG-TRN-03 : active members of its roles and groups, de-duplicated."""
        return get_user_model().objects.filter(pk__in=self.required_user_ids(), is_active=True)

    def status_for(self, user):
        """RG-TRN-14 : ``CompetencyCell`` (status, satisfying enrolment, valid until)."""
        from training.matrix import competency_cells

        return competency_cells([self], [user])[(self.pk, user.pk)]

    def coverage(self):
        """RG-TRN-15 : ``(covered, required, percent)``."""
        from training.matrix import coverage

        return coverage(self)
