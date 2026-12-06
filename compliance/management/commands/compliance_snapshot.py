# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Record today's compliance of every active framework (run daily)."""
from django.core.management.base import BaseCommand

from compliance.services import (
    active_frameworks_for_scoring,
    annotate_compliance_segments,
    record_compliance_snapshots,
)


class Command(BaseCommand):
    help = (
        "Record the compliance of every active framework for today, the points of "
        "the 30-day trend of the overall compliance. Run it once a day."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Compute and print, record nothing.")

    def handle(self, *args, **options):
        frameworks = annotate_compliance_segments(list(active_frameworks_for_scoring()))
        if options["dry_run"]:
            for fw in frameworks:
                self.stdout.write(f"{fw.reference} {fw.computed_compliance}%")
            self.stdout.write(f"{len(frameworks)} framework(s), nothing recorded (dry run).")
            return
        count = record_compliance_snapshots(frameworks)
        self.stdout.write(self.style.SUCCESS(f"{count} framework(s) recorded."))
