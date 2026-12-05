# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The RG-TRN rules held by the models and the services
(docs/specs/m9-training/README.md §2)."""
import datetime

import pytest
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError

from accounts.models import Notification
from accounts.constants import NotificationType
from accounts.tests.factories import GroupFactory, UserFactory
from context.tests.factories import RoleFactory
from core.lifecycle import DomainRefusalError, LifecycleError, LifecycleProtectedError
from training.constants import (
    CAMPAIGN_CLOSED,
    CAMPAIGN_RUNNING,
    CATALOGUE_ACTIVE,
    CATALOGUE_RETIRED,
    CompetencyStatus,
    EnrolmentChannel,
    EnrolmentStatus,
)
from training.matrix import build_matrix, competency_cells
from training.models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment
from training.services import (
    OUTCOME_ALREADY_DONE,
    OUTCOME_COMPLETE,
    OUTCOME_FAIL,
    OUTCOME_INVALID,
    OUTCOME_NOT_IN_AUDIENCE,
    OUTCOME_UNKNOWN_PERSON,
    import_completions,
    record_completions,
)
from training.tests.factories import (
    CompetencyFactory,
    TrainingCampaignFactory,
    TrainingCourseFactory,
    activate,
    launch,
)

pytestmark = pytest.mark.django_db

TODAY = datetime.date.today


def _complete(user, course, completed_on, score=None):
    """A completed enrolment of ``user`` in a fresh campaign of ``course``."""
    campaign = launch(TrainingCampaignFactory(course=course), [user])
    row = campaign.enrolments.get(user=user)
    row.complete(course.owner, completed_on, score)
    return row


class TestLifecycles:
    def test_each_model_runs_its_own_lifecycle(self):
        assert TrainingCourse().get_lifecycle().name == "training_course"
        assert Competency().get_lifecycle().name == "competency"
        assert TrainingCampaign().get_lifecycle().name == "training_campaign"

    def test_every_transition_asks_for_a_permission_and_none_leaves_archived(self):
        for model in (TrainingCourse, Competency, TrainingCampaign):
            lifecycle = model().get_lifecycle()
            assert not [t for t in lifecycle.transitions if t.source == "archived"]
            assert all(t.permission_action for t in lifecycle.transitions)


class TestCatalogue:
    def test_retiring_a_course_needs_a_comment(self):
        course = activate(TrainingCourseFactory())
        with pytest.raises(LifecycleError):
            course.transition_to(CATALOGUE_RETIRED, course.owner)
        course.transition_to(CATALOGUE_RETIRED, course.owner, comment="Replaced by the 2027 edition")
        assert course.workflow_state == CATALOGUE_RETIRED

    def test_a_competency_without_course_cannot_be_activated(self):
        """RG-TRN-03."""
        competency = CompetencyFactory()
        competency.required_for_groups.add(GroupFactory())
        with pytest.raises(LifecycleError):
            competency.transition_to(CATALOGUE_ACTIVE, competency.owner)
        competency.satisfied_by.add(TrainingCourseFactory())
        competency.transition_to(CATALOGUE_ACTIVE, competency.owner)
        assert competency.workflow_state == CATALOGUE_ACTIVE

    def test_a_draft_course_with_campaigns_cannot_be_deleted(self):
        """RG-TRN-04."""
        campaign = TrainingCampaignFactory()
        with pytest.raises(ProtectedError):
            campaign.course.delete()

    def test_an_active_course_cannot_be_deleted(self):
        course = activate(TrainingCourseFactory())
        with pytest.raises(LifecycleProtectedError):
            course.delete()

    def test_required_users_are_the_active_members_of_roles_and_groups(self):
        """RG-TRN-03."""
        role_user, group_user, inactive = UserFactory(), UserFactory(), UserFactory(is_active=False)
        role = RoleFactory()
        role.assigned_users.add(role_user, inactive)
        group = GroupFactory()
        group.users.add(group_user, role_user)
        competency = CompetencyFactory()
        competency.required_for_roles.add(role)
        competency.required_for_groups.add(group)
        assert set(competency.required_users()) == {role_user, group_user}


class TestCampaign:
    def test_launch_creates_one_row_per_addressee_and_notifies(self):
        """RG-TRN-05."""
        users = UserFactory.create_batch(3)
        group = GroupFactory()
        group.users.add(users[0], users[1])
        campaign = TrainingCampaignFactory()
        campaign.audience_groups.add(group)
        campaign.audience_users.add(users[1], users[2])
        launch(campaign)
        assert campaign.enrolments.count() == 3
        assert campaign.launched_at is not None
        assert Notification.objects.filter(notification_type=NotificationType.TRAINING_REQUESTED).count() == 3

    def test_launch_refuses_a_course_that_is_not_active(self):
        campaign = TrainingCampaignFactory()
        campaign.audience_users.add(UserFactory())
        with pytest.raises(DomainRefusalError):
            campaign.transition_to(CAMPAIGN_RUNNING, campaign.course.owner)

    def test_launch_refuses_a_past_due_date(self):
        """RG-TRN-06."""
        campaign = TrainingCampaignFactory(due_date=TODAY() - datetime.timedelta(days=1))
        with pytest.raises(DomainRefusalError):
            launch(campaign, [UserFactory()])

    def test_launch_refuses_an_empty_audience(self):
        with pytest.raises(LifecycleError):
            launch(TrainingCampaignFactory())

    def test_newcomers_are_added_on_demand(self):
        group = GroupFactory()
        first = UserFactory()
        group.users.add(first)
        campaign = TrainingCampaignFactory()
        campaign.audience_groups.add(group)
        launch(campaign)
        newcomer = UserFactory()
        group.users.add(newcomer)
        rows = campaign.add_newcomers(campaign.course.owner)
        assert [r.user for r in rows] == [newcomer]
        assert campaign.add_newcomers(campaign.course.owner) == []

    def test_closing_expires_pending_rows_and_freezes_the_rate(self):
        """RG-TRN-11 : completed / (all - excused), failed rows in the denominator."""
        users = UserFactory.create_batch(4)
        course = TrainingCourseFactory(pass_mark=70)
        campaign = launch(TrainingCampaignFactory(course=course), users)
        rows = {r.user_id: r for r in campaign.enrolments.all()}
        rows[users[0].pk].complete(course.owner, TODAY(), 90)
        rows[users[1].pk].complete(course.owner, TODAY(), 50)
        rows[users[2].pk].excuse(course.owner, "Left the company")
        campaign.transition_to(CAMPAIGN_CLOSED, course.owner)
        assert rows[users[3].pk].__class__.objects.get(pk=rows[users[3].pk].pk).status == EnrolmentStatus.EXPIRED
        assert campaign.completion_rate == 33


class TestEnrolment:
    def test_rows_are_write_once_and_never_deleted(self):
        """RG-TRN-07."""
        user = UserFactory()
        campaign = launch(TrainingCampaignFactory(), [user])
        row = campaign.enrolments.get()
        row.complete(campaign.course.owner, TODAY())
        row.score = 10
        with pytest.raises(ValidationError):
            row.save()
        with pytest.raises(ValidationError):
            row.delete()
        with pytest.raises(DomainRefusalError):
            row.excuse(campaign.course.owner, "too late")

    def test_trainer_recording_stamps_who_and_how(self):
        """RG-TRN-08."""
        user = UserFactory()
        campaign = launch(TrainingCampaignFactory(), [user])
        row = campaign.enrolments.get()
        trainer = UserFactory()
        row.complete(trainer, TODAY(), 80)
        row.refresh_from_db()
        assert (row.status, row.channel, row.recorded_by, row.score) == (
            EnrolmentStatus.COMPLETED, EnrolmentChannel.TRAINER, trainer, 80,
        )

    def test_self_attestation_only_when_allowed_and_only_by_the_addressee(self):
        """RG-TRN-08."""
        user, other = UserFactory(), UserFactory(is_superuser=True)
        campaign = launch(TrainingCampaignFactory(), [user])
        row = campaign.enrolments.get()
        with pytest.raises(DomainRefusalError):
            row.self_attest(user)
        TrainingCourse.objects.filter(pk=campaign.course_id).update(allows_self_attestation=True)
        row = TrainingEnrolment.objects.get(pk=row.pk)
        with pytest.raises(DomainRefusalError):
            row.self_attest(other)
        row.self_attest(user)
        row.refresh_from_db()
        assert row.status == EnrolmentStatus.COMPLETED
        assert row.channel == EnrolmentChannel.SELF
        assert campaign.course.title in row.statement

    def test_a_score_below_the_pass_mark_fails_the_row(self):
        """RG-TRN-09."""
        user = UserFactory()
        campaign = launch(TrainingCampaignFactory(course=TrainingCourseFactory(pass_mark=80)), [user])
        row = campaign.enrolments.get()
        row.complete(campaign.course.owner, TODAY(), 79)
        assert row.status == EnrolmentStatus.FAILED

    def test_completion_date_bounds(self):
        """RG-TRN-10."""
        user = UserFactory()
        campaign = launch(TrainingCampaignFactory(), [user])
        row = campaign.enrolments.get()
        with pytest.raises(DomainRefusalError):
            row.complete(campaign.course.owner, TODAY() + datetime.timedelta(days=1))
        with pytest.raises(DomainRefusalError):
            row.complete(campaign.course.owner, TODAY() - datetime.timedelta(days=91))
        row.complete(campaign.course.owner, TODAY() - datetime.timedelta(days=90))
        assert row.status == EnrolmentStatus.COMPLETED

    def test_excuse_needs_a_reason(self):
        user = UserFactory()
        row = launch(TrainingCampaignFactory(), [user]).enrolments.get()
        with pytest.raises(DomainRefusalError):
            row.excuse(user, "  ")

    def test_bulk_recording_is_all_or_nothing(self):
        users = UserFactory.create_batch(2)
        campaign = launch(TrainingCampaignFactory(), users)
        rows = list(campaign.enrolments.all())
        with pytest.raises(DomainRefusalError):
            record_completions(campaign, campaign.course.owner, [
                (rows[0], TODAY(), None), (rows[1], TODAY() + datetime.timedelta(days=3), None),
            ])
        assert campaign.enrolments.filter(status=EnrolmentStatus.PENDING).count() == 2


class TestImport:
    def _campaign(self, *users, pass_mark=None):
        return launch(TrainingCampaignFactory(course=TrainingCourseFactory(pass_mark=pass_mark)), list(users))

    def test_dry_run_changes_nothing_and_reports_every_line(self):
        """RG-TRN-12."""
        inside, done, outside = UserFactory(), UserFactory(), UserFactory()
        campaign = self._campaign(inside, done, pass_mark=50)
        campaign.enrolments.get(user=done).complete(campaign.course.owner, TODAY())
        today = TODAY().isoformat()
        csv_text = (
            "email,completed_on,score\n"
            f"{inside.email},{today},40\n"
            f"{done.email},{today},\n"
            f"{outside.email},{today},\n"
            f"nobody@example.org,{today},\n"
            f"{inside.email},not-a-date,\n"
        )
        report = import_completions(campaign, campaign.course.owner, csv_text, file_name="lms.csv", dry_run=True)
        assert [line.outcome for line in report.lines] == [
            OUTCOME_FAIL, OUTCOME_ALREADY_DONE, OUTCOME_NOT_IN_AUDIENCE, OUTCOME_UNKNOWN_PERSON, OUTCOME_INVALID,
        ]
        assert campaign.enrolments.filter(status=EnrolmentStatus.PENDING).count() == 1

    def test_confirmation_completes_pending_rows_with_the_file_fingerprint(self):
        """RG-TRN-13."""
        user, outside = UserFactory(), UserFactory()
        campaign = self._campaign(user)
        data = f"email;completed_on\n{user.email};{TODAY().isoformat()}\n{outside.email};{TODAY().isoformat()}\n".encode()
        report = import_completions(campaign, campaign.course.owner, data, file_name="lms.csv", dry_run=False)
        assert report.lines[0].outcome == OUTCOME_COMPLETE
        row = campaign.enrolments.get(user=user)
        assert row.status == EnrolmentStatus.COMPLETED
        assert row.channel == EnrolmentChannel.IMPORT
        assert row.import_file_name == "lms.csv"
        assert row.import_sha256 == report.sha256 and len(report.sha256) == 64
        assert not campaign.enrolments.filter(user=outside).exists()

    def test_an_import_needs_a_running_campaign_and_its_columns(self):
        campaign = TrainingCampaignFactory()
        with pytest.raises(DomainRefusalError):
            import_completions(campaign, UserFactory(), "email,completed_on\n")
        running = self._campaign(UserFactory())
        with pytest.raises(DomainRefusalError):
            import_completions(running, UserFactory(), "mail,date\n")

    def test_a_formula_is_read_as_text(self):
        user = UserFactory()
        campaign = self._campaign(user)
        report = import_completions(campaign, campaign.course.owner, "email,completed_on\n=1+1,2026-01-01\n")
        assert report.lines[0].outcome in (OUTCOME_UNKNOWN_PERSON, OUTCOME_INVALID)


class TestMatrix:
    def _competency(self, *courses, users=()):
        competency = CompetencyFactory()
        group = GroupFactory()
        group.users.add(*users)
        competency.required_for_groups.add(group)
        competency.satisfied_by.add(*courses)
        return competency

    def test_status_follows_the_validity_of_the_latest_completion(self):
        """RG-TRN-14."""
        course = TrainingCourseFactory(validity_months=12)
        fresh, expiring, expired, missing = UserFactory.create_batch(4)
        competency = self._competency(course, users=[fresh, expiring, expired, missing])
        today = TODAY()
        _complete(fresh, course, today - datetime.timedelta(days=10))
        row = _complete(expiring, course, today - datetime.timedelta(days=10))
        TrainingEnrolment.objects.filter(pk=row.pk).update(completed_on=today - datetime.timedelta(days=340))
        row = _complete(expired, course, today - datetime.timedelta(days=10))
        TrainingEnrolment.objects.filter(pk=row.pk).update(completed_on=today - datetime.timedelta(days=400))
        cells = competency_cells([competency], [fresh, expiring, expired, missing])
        assert [cells[(competency.pk, u.pk)].status for u in (fresh, expiring, expired, missing)] == [
            CompetencyStatus.UP_TO_DATE, CompetencyStatus.EXPIRING, CompetencyStatus.EXPIRED, CompetencyStatus.MISSING,
        ]
        assert competency.coverage() == (2, 4, 50)

    def test_any_satisfying_course_counts_and_a_failure_does_not(self):
        course_a = TrainingCourseFactory(validity_months=None)
        course_b = TrainingCourseFactory(pass_mark=90)
        user, failed = UserFactory(), UserFactory()
        competency = self._competency(course_a, course_b, users=[user, failed])
        _complete(user, course_a, TODAY())
        _complete(failed, course_b, TODAY(), score=10)
        assert competency.status_for(user).status == CompetencyStatus.UP_TO_DATE
        assert competency.status_for(user).valid_until is None
        assert competency.status_for(failed).status == CompetencyStatus.MISSING

    def test_the_matrix_filters_by_status(self):
        course = TrainingCourseFactory()
        done, missing = UserFactory(), UserFactory()
        competency = self._competency(course, users=[done, missing])
        _complete(done, course, TODAY())
        rows = build_matrix([competency], status=CompetencyStatus.MISSING)
        assert [row.user for row in rows] == [missing]
        assert len(build_matrix([competency])) == 2
