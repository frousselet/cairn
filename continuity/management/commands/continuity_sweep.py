# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Daily sweep of module 10 (business continuity) : exercise and review reminders.

Run once a day by cron, like the other deadline sweeps (see
docs/technical/operations.md). It changes no lifecycle state : *exercise
overdue* and *review due* are derived from the dates (RG-BCM-13), so the
sweep only tells people (README §7).

- ``EXERCISE_DUE`` : an active plan whose next exercise date falls within
  ``EXERCISE_DUE_REMINDER_DAYS``; sent once per cycle to the plan owner.
- ``EXERCISE_OVERDUE`` : an active plan whose next exercise date has passed;
  sent once, then again every ``OVERDUE_REMINDER_INTERVAL_DAYS``.
- ``BIA_REVIEW_DUE`` : a validated analysis past its review date; sent once,
  then again every ``OVERDUE_REMINDER_INTERVAL_DAYS``.

``last_reminded_at`` records each reminder through a queryset ``update()`` :
a system stamp, not an edit, so it neither bumps the version nor writes a
history row. Idempotent : a second run the same day sends nothing.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from continuity.constants import EXERCISE_DUE_REMINDER_DAYS, OVERDUE_REMINDER_INTERVAL_DAYS
from continuity.models import BusinessImpactAnalysis, ContinuityPlan
from continuity.notifications import notify_bia_review_due, notify_exercise_due
from core.lifecycle import reportable


def _last(record):
    return timezone.localdate(record.last_reminded_at) if record.last_reminded_at else None


def due_reminder_needed(plan, today):
    """The "due soon" reminder of the plan's current cycle is owed : none was
    sent since the window of this due date opened."""
    last = _last(plan)
    return last is None or last < plan.next_exercise_due - timedelta(days=EXERCISE_DUE_REMINDER_DAYS)


def overdue_reminder_needed(due_on, last, today):
    """The first reminder after ``due_on``, then one every interval."""
    if last is None or last <= due_on:
        return True
    return (today - last).days >= OVERDUE_REMINDER_INTERVAL_DAYS


class Command(BaseCommand):
    help = (
        f"Send the continuity reminders : exercises due within {EXERCISE_DUE_REMINDER_DAYS} days, "
        f"exercises overdue and impact analyses past their review date (once, then every "
        f"{OVERDUE_REMINDER_INTERVAL_DAYS} days). Run daily."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report the reminders without sending them.")

    def handle(self, *args, **options):
        today = timezone.localdate()
        dry_run = options["dry_run"]
        due, overdue = self._sweep_plans(today, dry_run)
        reviews = self._sweep_analyses(today, dry_run)
        verb = "Would send" if dry_run else "Sent"
        self.stdout.write(self.style.SUCCESS(
            f"{verb} {due} exercise-due, {overdue} exercise-overdue and {reviews} review-due reminder(s)."
        ))

    def _sweep_plans(self, today, dry_run):
        due_count = overdue_count = 0
        now = timezone.now()
        plans = reportable(ContinuityPlan.objects.filter(next_exercise_due__isnull=False, owner__isnull=False))
        horizon = today + timedelta(days=EXERCISE_DUE_REMINDER_DAYS)
        for plan in plans.filter(next_exercise_due__gte=today, next_exercise_due__lte=horizon).order_by("reference"):
            if not due_reminder_needed(plan, today):
                continue
            due_count += 1
            self.stdout.write(f"  exercise due : {plan.reference} on {plan.next_exercise_due.isoformat()}")
            if not dry_run and notify_exercise_due(plan, overdue=False):
                ContinuityPlan.objects.filter(pk=plan.pk).update(last_reminded_at=now)
        for plan in plans.filter(next_exercise_due__lt=today).order_by("reference"):
            if not overdue_reminder_needed(plan.next_exercise_due, _last(plan), today):
                continue
            overdue_count += 1
            self.stdout.write(f"  exercise overdue : {plan.reference} since {plan.next_exercise_due.isoformat()}")
            if not dry_run and notify_exercise_due(plan, overdue=True):
                ContinuityPlan.objects.filter(pk=plan.pk).update(last_reminded_at=now)
        return due_count, overdue_count

    def _sweep_analyses(self, today, dry_run):
        count = 0
        now = timezone.now()
        analyses = reportable(BusinessImpactAnalysis.objects.filter(owner__isnull=False)).order_by("reference")
        for analysis in analyses:
            review = analysis.next_review_date
            if review is None or review >= today or not overdue_reminder_needed(review, _last(analysis), today):
                continue
            count += 1
            self.stdout.write(f"  review due : {analysis.reference} since {review.isoformat()}")
            if not dry_run and notify_bia_review_due(analysis):
                BusinessImpactAnalysis.objects.filter(pk=analysis.pk).update(last_reminded_at=now)
        return count
