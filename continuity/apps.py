# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class ContinuityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "continuity"
    verbose_name = _("Business continuity")

    def ready(self):
        # Register the module's four lifecycles before any model resolves its
        # own. Omitting this import FAILS SILENTLY : `lifecycle_name_for` falls
        # back to the default 4-state lifecycle (tests assert each model's).
        from continuity import lifecycles  # noqa: F401
        from continuity import signals  # noqa: F401
