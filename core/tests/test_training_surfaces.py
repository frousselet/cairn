# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Module 9 on the platform surfaces (README §8) : global search, calendar,
dashboard widget, kanban trainings, predefined indicators, the management
review card (RG-TRN-20), the dashboard refresh registration and the daily
sweep (README §7)."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.constants import NotificationType
from accounts.models import Notification
from accounts.tests.factories import GroupFactory, UserFactory
from context.constants import PREDEFINED_SOURCE_FORMAT, PredefinedIndicatorSource
from context.models import Indicator
from core.dashboard import WIDGETS_BY_ID
from core.kanban import TODO, build_kanban_columns
from core.signals import _get_dashboard_models
from core.views import get_calendar_events, training_dashboard_context
from training.constants import CAMPAIGN_CLOSED, EnrolmentChannel, EnrolmentStatus
from training.models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment
from training.tests.factories import CompetencyFactory, TrainingCampaignFactory, TrainingCourseFactory, activate, launch

pytestmark = pytest.mark.django_db


def _admin():
    return UserFactory(is_superuser=True)


def _competency_for(user, course=None):
    """An active competency required of ``user`` (through a group), given by ``course``."""
    group = GroupFactory()
    group.users.add(user)
    competency = CompetencyFactory()
    competency.required_for_groups.add(group)
    competency.satisfied_by.add(course or TrainingCourseFactory())
    return activate(competency)


def _completed(user, course, completed_on, recorder=None):
    """A completion of ``course`` by ``user`` on ``completed_on``, recorded in a running campaign."""
    campaign = launch(TrainingCampaignFactory(course=course), [user])
    row = campaign.enrolments.get(user=user)
    # A completion before the launch is accepted within PRIOR_COMPLETION_DAYS
    # only : older dates are written directly, as an earlier campaign would.
    TrainingEnrolment.objects.filter(pk=row.pk).update(
        status=EnrolmentStatus.COMPLETED, completed_on=completed_on, channel=EnrolmentChannel.TRAINER,
    )
    return campaign


class TestGlobalSearch:
    def _search(self, user, q):
        client = Client()
        client.force_login(user)
        return client.get(reverse("global-search"), {"q": q}).json()["results"]

    def test_finds_courses_competencies_and_campaigns(self):
        course = TrainingCourseFactory(title="Zephyr awareness")
        CompetencyFactory(name="Zephyr handling")
        TrainingCampaignFactory(course=course, name="Zephyr campaign")
        groups = {g["label"]: g for g in self._search(_admin(), "Zephyr")}
        assert groups["Training courses"]["items"][0]["url"] == reverse("training:course-detail", args=[course.pk])
        assert "Competencies" in groups and "Training campaigns" in groups

    def test_hidden_without_the_read_permission(self):
        TrainingCourseFactory(title="Zephyr awareness")
        labels = {g["label"] for g in self._search(UserFactory(), "Zephyr")}
        assert "Training courses" not in labels


class TestCalendar:
    def test_due_dates_and_sessions_of_reportable_campaigns(self):
        running = launch(TrainingCampaignFactory(session_date=timezone.now() + timedelta(days=2)), [UserFactory()])
        closed = launch(TrainingCampaignFactory(), [UserFactory()])
        closed.transition_to(CAMPAIGN_CLOSED, closed.course.owner)
        TrainingCampaignFactory(name="Draft campaign")
        events = get_calendar_events(_admin(), categories=["training"])
        by_title = {}
        for event in events:
            by_title.setdefault(event["plain_title"], []).append(event)
        assert len(by_title[str(running)]) == 2  # due date and session
        assert all(not e["is_done"] for e in by_title[str(running)])
        assert by_title[str(closed)][0]["is_done"] is True
        assert not any("Draft campaign" in t for t in by_title)

    def test_category_is_registered_and_gated(self):
        from core.views import ALL_CATEGORIES, CATEGORY_LABELS

        assert "training" in ALL_CATEGORIES and "training" in CATEGORY_LABELS
        launch(TrainingCampaignFactory(), [UserFactory()])
        assert get_calendar_events(UserFactory(), categories=["training"]) == []


class TestDashboardWidget:
    def test_widget_is_registered(self):
        assert WIDGETS_BY_ID["training"].template == "dashboard/widgets/training.html"

    def test_context_counts_campaigns_and_coverage(self):
        today = timezone.localdate()
        done, missing, expired = UserFactory(), UserFactory(), UserFactory()
        course = activate(TrainingCourseFactory(validity_months=12))
        group = GroupFactory()
        group.users.add(done, missing, expired)
        competency = CompetencyFactory()
        competency.required_for_groups.add(group)
        competency.satisfied_by.add(course)
        activate(competency)
        _completed(done, course, today)
        _completed(expired, course, today - timedelta(days=500))
        campaign = launch(TrainingCampaignFactory(course=course), [missing, UserFactory()])
        campaign.enrolments.get(user=missing).complete(_admin(), today, None)

        ctx = training_dashboard_context(_admin(), today)
        assert ctx["training_running_campaign_count"] == 3
        assert ctx["training_required_people"] == 3
        assert ctx["training_coverage"] == 67
        assert ctx["training_expired_count"] == 1
        assert ctx["training_missing_count"] == 0

    def test_context_is_permission_gated(self):
        launch(TrainingCampaignFactory(), [UserFactory()])
        ctx = training_dashboard_context(UserFactory(), timezone.localdate())
        assert ctx["training_running_campaigns"] == [] and ctx["training_coverage"] is None

    def test_home_renders_the_widget(self):
        launch(TrainingCampaignFactory(name="Awareness for the home page"), [UserFactory()])
        client = Client()
        client.force_login(_admin())
        body = client.get(reverse("home")).content.decode()
        assert "Awareness for the home page" in body and "trw-stats" in body

    def test_models_refresh_the_dashboard(self):
        for model in (TrainingCourse, Competency, TrainingCampaign, TrainingEnrolment):
            assert model in _get_dashboard_models()


class TestKanbanTrainings:
    def test_own_pending_enrolment_is_in_todo_with_no_permission(self):
        user = UserFactory()
        campaign = launch(TrainingCampaignFactory(), [user, UserFactory()])
        cols = {c["key"]: c for c in build_kanban_columns(user)}
        cards = [c for c in cols[TODO]["cards"] if c["type_key"] == "training"]
        assert len(cards) == 1
        assert cards[0]["url"] == reverse("training:my-trainings")
        assert cards[0]["due_date"] == campaign.due_date

    def test_done_and_other_people_enrolments_are_not_shown(self):
        user = UserFactory()
        campaign = launch(TrainingCampaignFactory(), [user, UserFactory()])
        campaign.enrolments.get(user=user).complete(_admin(), timezone.localdate(), None)
        cards = [c for col in build_kanban_columns(user) for c in col["cards"] if c["type_key"] == "training"]
        assert cards == []


class TestPredefinedIndicators:
    def _value(self, source):
        return Indicator(name="x", is_internal=True, internal_source=source).compute_internal_value()

    def test_formats_are_declared(self):
        assert PREDEFINED_SOURCE_FORMAT[PredefinedIndicatorSource.TRAINING_COMPLETION_RATE] == ("number", "%")
        assert PREDEFINED_SOURCE_FORMAT[PredefinedIndicatorSource.COMPETENCY_COVERAGE] == ("number", "%")

    def test_completion_rate_ignores_excused_and_draft_campaigns(self):
        a, b, c, d = UserFactory.create_batch(4)
        campaign = launch(TrainingCampaignFactory(), [a, b, c, d])
        campaign.enrolments.get(user=a).complete(_admin(), timezone.localdate(), None)
        campaign.enrolments.get(user=b).excuse(_admin(), "Left the company")
        TrainingCampaignFactory().audience_users.set([UserFactory()])
        assert self._value(PredefinedIndicatorSource.TRAINING_COMPLETION_RATE) == "33.3"

    def test_competency_coverage(self):
        held, missing = UserFactory(), UserFactory()
        course = activate(TrainingCourseFactory())
        group = GroupFactory()
        group.users.add(held, missing)
        competency = CompetencyFactory()
        competency.required_for_groups.add(group)
        competency.satisfied_by.add(course)
        activate(competency)
        _completed(held, course, timezone.localdate())
        assert self._value(PredefinedIndicatorSource.COMPETENCY_COVERAGE) == "50.0"

    def test_with_nothing_to_count(self):
        assert self._value(PredefinedIndicatorSource.TRAINING_COMPLETION_RATE) == "0"
        assert self._value(PredefinedIndicatorSource.COMPETENCY_COVERAGE) == "0"


class TestManagementReviewCard:
    def test_closed_campaigns_coverage_and_expired_people(self):
        from reports.management_review_views import training_for_review
        from reports.tests.factories import ManagementReviewFactory

        today = timezone.localdate()
        person = UserFactory()
        course = activate(TrainingCourseFactory(validity_months=12))
        _competency_for(person, course)
        _completed(person, course, today - timedelta(days=500))
        closed = launch(TrainingCampaignFactory(course=course), [UserFactory()])
        closed.transition_to(CAMPAIGN_CLOSED, course.owner)
        review = ManagementReviewFactory(period_start=today - timedelta(days=30), period_end=today + timedelta(days=1))
        data = training_for_review(review, _admin())
        assert [row["campaign"] for row in data["campaigns"]] == [closed]
        assert data["coverage"] == 0
        assert data["expired_people"] == [person]
        assert training_for_review(review, UserFactory()) is None


class TestSweep:
    def _run(self, *args):
        out = StringIO()
        call_command("training_sweep", *args, stdout=out)
        return out.getvalue()

    def test_reminder_before_and_after_the_due_date_once_each(self):
        user = UserFactory()
        campaign = launch(TrainingCampaignFactory(due_date=timezone.localdate() + timedelta(days=30)), [user])
        row = campaign.enrolments.get()
        TrainingEnrolment.objects.filter(pk=row.pk).update(requested_at=timezone.now() - timedelta(days=40))
        TrainingCampaign.objects.filter(pk=campaign.pk).update(due_date=timezone.localdate() + timedelta(days=3))
        self._run()
        self._run()
        reminders = Notification.objects.filter(recipient=user, notification_type=NotificationType.TRAINING_REMINDER)
        assert reminders.count() == 1
        # Four days later, the due date has passed.
        TrainingEnrolment.objects.filter(pk=row.pk).update(last_reminded_at=timezone.now() - timedelta(days=4))
        TrainingCampaign.objects.filter(pk=campaign.pk).update(due_date=timezone.localdate() - timedelta(days=1))
        self._run()
        self._run()
        assert reminders.count() == 2

    def test_dry_run_sends_nothing(self):
        user = UserFactory()
        course = activate(TrainingCourseFactory(validity_months=12))
        _competency_for(user, course)
        _completed(user, course, timezone.localdate() - timedelta(days=340))
        assert "Would send 0 training reminder(s) and 1 expiring" in self._run("--dry-run")
        assert not Notification.objects.filter(notification_type=NotificationType.COMPETENCY_EXPIRING).exists()

    def test_expiring_competency_is_told_once_per_completion(self):
        user = UserFactory()
        course = activate(TrainingCourseFactory(validity_months=12))
        competency = _competency_for(user, course)
        _completed(user, course, timezone.localdate() - timedelta(days=340))
        self._run()
        self._run()
        sent = Notification.objects.filter(notification_type=NotificationType.COMPETENCY_EXPIRING)
        assert sent.filter(recipient=user).count() == 1
        assert sent.filter(recipient=competency.owner).count() == 1
