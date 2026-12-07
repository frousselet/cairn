# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Run one pass of the webhook worker : settle the queued events, send what is due, prune."""

from django.conf import settings
from django.core.management.base import BaseCommand

from webhooks.delivery import run


class Command(BaseCommand):
    help = "Send the webhook deliveries that are due (one pass of the worker the server processes run)."

    def handle(self, *args, **options):
        if not getattr(settings, "WEBHOOKS_ENABLED", False):
            self.stdout.write("Webhooks are off (WEBHOOKS_ENABLED) : nothing to send.")
            return
        done = run()
        self.stdout.write(
            f"{done['settled']} events settled, {done['attempted']} delivery attempts, "
            f"{done['pruned']} old deliveries pruned."
        )
