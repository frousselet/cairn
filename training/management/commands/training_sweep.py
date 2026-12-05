# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Daily sweep of module 9 (training) : training reminders and expiring
competencies (README §7).

Designed to be run once a day by cron, like the other sweeps (see
docs/technical/operations.md). It changes no lifecycle state : a competency's
status is always derived from the dates (RG-TRN-14), so the sweep only tells
people.

- ``TRAINING_REMINDER`` : a pending enrolment of a running campaign, once
  ``TRAINING_REMINDER_DAYS`` before the due date and once the day after it,
  ``last_reminded_at`` recording each so a rerun sends nothing twice.
- ``COMPETENCY_EXPIRING`` : a person whose required, active competency turns
  ``expiring`` (valid for less than ``EXPIRING_WITHIN_DAYS``), told once per
  completion with the owner of the competency in copy, and the running
  campaigns of a satisfying course named (RG-TRN-19).

Idempotent : running it twice the same day sends nothing the second time.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.lifecycle import reportable
from training.constants import (
    CAMPAIGN_RUNNING,
    EXPIRING_WITHIN_DAYS,
    TRAINING_REMINDER_DAYS,
    CompetencyStatus,
    EnrolmentStatus,
)
from training.matrix import build_matrix
from training.models import Competency, TrainingCampaign, TrainingEnrolment
from training.notifications import competency_expiring_sent, notify_competency_expiring, notify_training_reminder


class Command(BaseCommand):
    help = (
        f"Send the training reminders ({TRAINING_REMINDER_DAYS} days before a campaign's "
        "due date and the day after it) and tell people whose competency expires within "
        f"{EXPIRING_WITHIN_DAYS} days, once per completion. Run daily."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report the notifications that would be sent without sending anything.",
        )

    def handle(self, *args, **options):
        today = timezone.localdate()
        dry_run = options["dry_run"]
        reminded = self._sweep_reminders(today, dry_run)
        expiring = self._sweep_expiring(today, dry_run)
        verb = "Would send" if dry_run else "Sent"
        self.stdout.write(self.style.SUCCESS(
            f"{verb} {reminded} training reminder(s) and {expiring} expiring competency notice(s)."
        ))

    # --- Reminders (README §7) ---------------------------------------------

    def _sweep_reminders(self, today, dry_run):
        count = 0
        rows = (
            TrainingEnrolment.objects.filter(
                status=EnrolmentStatus.PENDING, campaign__workflow_state=CAMPAIGN_RUNNING,
            )
            .select_related("campaign__course", "user")
            .order_by("campaign__due_date", "pk")
        )
        now = timezone.now()
        for row in rows:
            if not self._reminder_due(row, today):
                continue
            count += 1
            self.stdout.write(f"  training reminder : {row.campaign.reference} -> {row.user.email}")
            if dry_run:
                continue
            if notify_training_reminder(row):
                # Allowed while the row is pending, the one field the system may still touch.
                row.last_reminded_at = now
                row.save(update_fields=["last_reminded_at"])
        return count

    @staticmethod
    def _reminder_due(row, today):
        """The two reminder moments of a pending enrolment : from
        ``TRAINING_REMINDER_DAYS`` before the due date, and from the day after
        it. Each is sent once, ``last_reminded_at`` recording it."""
        due_date = row.campaign.due_date
        pre_start = due_date - timedelta(days=TRAINING_REMINDER_DAYS)
        last = timezone.localdate(row.last_reminded_at) if row.last_reminded_at else None
        if today > due_date:
            return last is None or last <= due_date
        if pre_start <= today <= due_date:
            # Enrolled inside the window : the request itself just told them.
            if timezone.localdate(row.requested_at) >= pre_start:
                return False
            return last is None or last < pre_start
        return False

    # --- Expiring competencies (RG-TRN-14, RG-TRN-19) ------------------------

    def _sweep_expiring(self, today, dry_run):
        count = 0
        competencies = list(
            reportable(Competency.objects.all())
            .select_related("owner")
            .prefetch_related("required_for_roles", "required_for_groups", "satisfied_by")
        )
        by_pk = {c.pk: c for c in competencies}
        running = {}
        for row in build_matrix(competencies, status=CompetencyStatus.EXPIRING, today=today):
            for competency_pk, cell in row.cells.items():
                competency = by_pk[competency_pk]
                if competency_expiring_sent(competency, row.user, cell.completed_on):
                    continue
                count += 1
                self.stdout.write(
                    f"  competency expiring : {competency.reference} for {row.user.email} "
                    f"on {cell.valid_until.isoformat()}"
                )
                if dry_run:
                    continue
                if competency_pk not in running:
                    running[competency_pk] = list(
                        TrainingCampaign.objects.filter(
                            workflow_state=CAMPAIGN_RUNNING,
                            course__in=competency.satisfied_by.all(),
                        ).order_by("due_date")
                    )
                notify_competency_expiring(competency, row.user, cell, running[competency_pk])
        return count
