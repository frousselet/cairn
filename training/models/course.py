# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""An entry of the training catalogue (ISO/IEC 27001:2022 clause 7.2, 7.3, A.6.3).

What is taught, how, for how long, by whom, and how long a completion stays
valid (RG-TRN-02). A course is created with its title, its type, its delivery,
its validity and its owner, then completed on its page, which lists what it
still needs (``COMPLETENESS``). See docs/specs/m9-training/training-course.md.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext, gettext_lazy as _
from simple_history.models import HistoricalRecords

from context.models.base import ScopedModel
from core.completeness import Completeness, Requirement
from training.constants import CATALOGUE_ACTIVE, REFERENCE_PREFIXES, CourseType, Delivery


def default_attestation_statement():
    return gettext("I have completed {title}.")


class TrainingCourse(ScopedModel):
    REFERENCE_PREFIX = REFERENCE_PREFIXES["TrainingCourse"]
    LIFECYCLE_NAME = "training_course"

    title = models.CharField(_("Title"), max_length=255)
    description = models.TextField(_("Description"), blank=True, default="")
    course_type = models.CharField(
        _("Course type"), max_length=30, choices=CourseType.choices, default=CourseType.AWARENESS,
    )
    delivery = models.CharField(
        _("Delivery mode"), max_length=20, choices=Delivery.choices, default=Delivery.ELEARNING,
    )
    duration_minutes = models.PositiveIntegerField(
        _("Duration (minutes)"), null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(6000)],
    )
    provider = models.CharField(_("Provider"), max_length=255, blank=True, default="")
    provider_supplier = models.ForeignKey(
        "assets.Supplier", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="training_courses", verbose_name=_("Provider (supplier)"),
    )
    validity_months = models.PositiveSmallIntegerField(
        _("Validity (months)"), null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(60)],
    )
    pass_mark = models.PositiveSmallIntegerField(
        _("Pass mark"), null=True, blank=True, validators=[MaxValueValidator(100)],
    )
    allows_self_attestation = models.BooleanField(_("Allows self-attestation"), default=False)
    attestation_statement = models.CharField(
        _("Attestation statement"), max_length=500, default=default_attestation_statement,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="owned_training_courses", verbose_name=_("Owner"),
    )
    requirements = models.ManyToManyField(
        "compliance.Requirement", blank=True, related_name="training_courses",
        verbose_name=_("Linked requirements"),
    )
    policies = models.ManyToManyField(
        "documents.Policy", blank=True, related_name="training_courses", verbose_name=_("Documents taught"),
    )
    history = HistoricalRecords()

    COMPLETENESS = Completeness(
        Requirement("owner", _("assign an owner"), fields=["owner"], section="general", blocking=False),
        Requirement(
            "description", _("describe the course"), fields=["description"], section="general", blocking=False,
        ),
        Requirement(
            "requirements", _("choose the requirements"), fields=["requirements"], section="links",
            blocking=False,
        ),
        before=(CATALOGUE_ACTIVE,),
    )

    class Meta(ScopedModel.Meta):
        ordering = ["reference"]
        verbose_name = _("Training course")
        verbose_name_plural = _("Training courses")

    def __str__(self):
        return f"{self.reference} : {self.title}"

    def get_absolute_url(self):
        return reverse("training:course-detail", args=[self.pk])

    @property
    def workflow_perm_namespace(self):
        return "training.course"

    def statement_for(self):
        return (self.attestation_statement or default_attestation_statement()).replace("{title}", self.title)
