# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
import os
import sys

from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class WebhooksConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "webhooks"
    verbose_name = _("Webhooks")

    def ready(self):
        # The receivers are connected in every process : they return at once
        # while WEBHOOKS_ENABLED is off, and a command that changes records
        # (an import) emits its events like a request does.
        from webhooks import events

        events.connect()

        from django.conf import settings

        if not getattr(settings, "WEBHOOKS_ENABLED", False):
            return
        # The worker runs in server processes only, as the SPOF scheduler does
        # (assets/apps.py) : never in the tests, a command or a script.
        if "pytest" in sys.modules or "test" in sys.argv:
            return
        proc = sys.argv[0] if sys.argv else ""
        is_server = any(proc.endswith(name) for name in ("uvicorn", "gunicorn", "daphne", "hypercorn"))
        is_runserver = proc.endswith("manage.py") and "runserver" in sys.argv
        if not (is_server or is_runserver):
            return
        if os.environ.get("RUN_MAIN", "true") == "true":
            from webhooks.scheduler import start_webhook_worker

            start_webhook_worker()
