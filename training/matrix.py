# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The competency matrix (RG-TRN-14, RG-TRN-15) : derived, never stored.

For a person and a competency they are required to hold, the status follows
their completed enrolments in any campaign of any satisfying course : the
completion that stays valid the longest decides. ``up_to_date`` while it is
valid beyond ``EXPIRING_WITHIN_DAYS``, ``expiring`` within them, ``expired``
once its validity is over, ``missing`` without any completion. A failed row
satisfies nothing.
"""

import datetime
from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.utils import timezone

from documents.models.policy import add_months
from training.constants import EXPIRING_WITHIN_DAYS, CompetencyStatus, EnrolmentStatus

NEVER = datetime.date.max


@dataclass
class CompetencyCell:
    status: str
    enrolment: object = None
    completed_on: datetime.date | None = None
    valid_until: datetime.date | None = None

    @property
    def covered(self):
        return self.status in (CompetencyStatus.UP_TO_DATE, CompetencyStatus.EXPIRING)


def status_from(valid_until, today=None):
    """The status of a completion whose last valid day is ``valid_until``
    (``NEVER`` when it does not expire)."""
    today = today or timezone.localdate()
    if valid_until is None:
        return CompetencyStatus.MISSING
    if valid_until != NEVER and valid_until <= today:
        return CompetencyStatus.EXPIRED
    if valid_until != NEVER and valid_until <= today + datetime.timedelta(days=EXPIRING_WITHIN_DAYS):
        return CompetencyStatus.EXPIRING
    return CompetencyStatus.UP_TO_DATE


def _best_completions(user_ids, course_ids):
    """``{(user_id, course_id): (valid_until, enrolment)}`` keeping, for each
    pair, the completion valid the longest."""
    from training.models import TrainingEnrolment

    best = {}
    rows = (
        TrainingEnrolment.objects.filter(
            status=EnrolmentStatus.COMPLETED, user_id__in=user_ids, campaign__course_id__in=course_ids,
        )
        .select_related("campaign__course")
        .order_by("completed_on")
    )
    for row in rows:
        months = row.campaign.course.validity_months
        until = add_months(row.completed_on, months) if months else NEVER
        key = (row.user_id, row.campaign.course_id)
        if key not in best or until >= best[key][0]:
            best[key] = (until, row)
    return best


def competency_cells(competencies, users, today=None):
    """``{(competency_id, user_id): CompetencyCell}`` for every pair given."""
    today = today or timezone.localdate()
    competencies = list(competencies)
    user_ids = [u.pk if hasattr(u, "pk") else u for u in users]
    courses = {c.pk: list(c.satisfied_by.values_list("pk", flat=True)) for c in competencies}
    all_courses = {pk for ids in courses.values() for pk in ids}
    best = _best_completions(user_ids, all_courses)
    cells = {}
    for competency in competencies:
        for uid in user_ids:
            chosen = None
            for course_id in courses[competency.pk]:
                found = best.get((uid, course_id))
                if found and (chosen is None or found[0] > chosen[0]):
                    chosen = found
            if chosen is None:
                cells[(competency.pk, uid)] = CompetencyCell(CompetencyStatus.MISSING)
            else:
                until, row = chosen
                cells[(competency.pk, uid)] = CompetencyCell(
                    status_from(until, today), row, row.completed_on, None if until == NEVER else until,
                )
    return cells


def coverage(competency, today=None):
    """RG-TRN-15 : ``(covered, required, percent)`` of one competency."""
    users = list(competency.required_users())
    if not users:
        return 0, 0, 0
    cells = competency_cells([competency], users, today)
    covered = sum(1 for cell in cells.values() if cell.covered)
    return covered, len(users), round(100 * covered / len(users))


@dataclass
class MatrixRow:
    user: object
    cells: dict  # competency_id -> CompetencyCell, only where required


def build_matrix(competencies, *, user=None, role=None, status=None, today=None):
    """The matrix : one row per person required to hold at least one of the
    ``competencies``, a cell per competency they are required to hold.

    ``user`` and ``role`` narrow the persons; ``status`` keeps the persons with
    at least one cell in that status (and only those cells).
    """
    competencies = list(competencies)
    required = {c.pk: c.required_user_ids() for c in competencies}
    ids = set().union(*required.values()) if required else set()
    User = get_user_model()
    people = User.objects.filter(pk__in=ids, is_active=True)
    if user is not None:
        people = people.filter(pk=getattr(user, "pk", user))
    if role is not None:
        people = people.filter(pk__in=role.assigned_users.values_list("pk", flat=True))
    people = list(people.order_by("last_name", "first_name", "email"))
    cells = competency_cells(competencies, people, today)
    rows = []
    for person in people:
        mine = {
            c.pk: cells[(c.pk, person.pk)] for c in competencies if person.pk in required[c.pk]
        }
        if status:
            mine = {k: v for k, v in mine.items() if v.status == status}
            if not mine:
                continue
        rows.append(MatrixRow(person, mine))
    return rows


def competencies_of(user, competencies, today=None):
    """``[(competency, cell)]`` for the competencies ``user`` is required to hold."""
    mine = [c for c in competencies if user.pk in c.required_user_ids()]
    cells = competency_cells(mine, [user], today)
    return [(c, cells[(c.pk, user.pk)]) for c in mine]
