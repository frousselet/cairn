# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from assets.constants import AssetGroupStatus, SupportAssetType
from context.models.base import ScopedModel
from core.completeness import Completeness, Requirement


class AssetGroup(ScopedModel):
    REFERENCE_PREFIX = "AGRP"

    name = models.CharField(_("Name"), max_length=255)
    description = models.TextField(_("Description"), blank=True, default="")
    type = models.CharField(
        _("Type"), max_length=20, choices=SupportAssetType.choices
    )
    members = models.ManyToManyField(
        "assets.SupportAsset",
        blank=True,
        related_name="groups",
        verbose_name=_("Members"),
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_asset_groups",
        verbose_name=_("Owner"),
    )
    status = models.CharField(
        _("Status"),
        max_length=20,
        choices=AssetGroupStatus.choices,
        default=AssetGroupStatus.ACTIVE,
    )

    history = HistoricalRecords()

    # A group with nothing in it gathers nothing : advised, never blocking.
    COMPLETENESS = Completeness(
        Requirement(
            "members", _("add members"),
            fields=["members"], section="members", blocking=False,
        ),
    )

    class Meta(ScopedModel.Meta):
        verbose_name = _("Asset group")
        verbose_name_plural = _("Asset groups")

    @property
    def workflow_perm_namespace(self):
        """The permission feature of the record : ``assets.group.*``, not the model name."""
        return "assets.group"

    def __str__(self):
        return f"{self.reference} : {self.name}"

    def get_absolute_url(self):
        return reverse("assets:group-detail", kwargs={"pk": self.pk})
