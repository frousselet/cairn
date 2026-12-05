# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The web interface of module 9 (training) : pages, acts, tenancy and RG-TRN-16."""
import datetime

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from accounts.tests.factories import GroupFactory, PermissionFactory, UserFactory
from context.tests.factories import ScopeFactory
from training.constants import EnrolmentChannel, EnrolmentStatus
from training.models import Competency, TrainingCampaign, TrainingCourse
from training.tests.factories import (
    CompetencyFactory,
    TrainingCampaignFactory,
    TrainingCourseFactory,
    activate,
    launch,
)

pytestmark = pytest.mark.django_db

HTMX_DRAWER = {"HTTP_HX_REQUEST": "true", "HTTP_HX_TARGET": "drawer-form-content"}
TODAY = datetime.date.today


def _user(*codenames, scopes=()):
    user = UserFactory()
    group = GroupFactory()
    for codename in codenames:
        group.permissions.add(PermissionFactory(codename=codename))
    if scopes:
        group.allowed_scopes.add(*scopes)
    group.users.add(user)
    return user


def _client(user):
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def admin():
    return UserFactory(is_superuser=True)


@pytest.fixture
def admin_client(admin):
    return _client(admin)


@pytest.fixture
def running(admin):
    users = UserFactory.create_batch(2)
    campaign = launch(TrainingCampaignFactory(course=TrainingCourseFactory(owner=admin, pass_mark=50)), users)
    return campaign, users


class TestPages:
    def test_every_page_renders(self, admin_client, running):
        campaign, _users = running
        competency = CompetencyFactory()
        competency.satisfied_by.add(campaign.course)
        pages = [
            reverse("training:course-list"),
            reverse("training:course-table-body"),
            reverse("training:course-detail", args=[campaign.course.pk]),
            reverse("training:course-create"),
            reverse("training:competency-list"),
            reverse("training:competency-table-body"),
            reverse("training:competency-detail", args=[competency.pk]),
            reverse("training:competency-create"),
            reverse("training:campaign-list"),
            reverse("training:campaign-table-body"),
            reverse("training:campaign-detail", args=[campaign.pk]),
            reverse("training:campaign-create") + f"?course={campaign.course.pk}",
            reverse("training:campaign-record", args=[campaign.pk]),
            reverse("training:campaign-import", args=[campaign.pk]),
            reverse("training:matrix"),
            reverse("training:my-trainings"),
        ]
        for url in pages:
            assert admin_client.get(url).status_code == 200, url
        assert admin_client.get(reverse("training:course-create"), **HTMX_DRAWER).status_code == 200

    def test_the_registers_need_their_permission(self):
        client = _client(_user())
        for name in ("training:course-list", "training:competency-list", "training:campaign-list", "training:matrix"):
            assert client.get(reverse(name)).status_code in (302, 403), name
        assert client.get(reverse("training:my-trainings")).status_code == 200


class TestCreation:
    def test_a_course_is_created_short_and_lands_on_its_page(self, admin_client):
        response = admin_client.post(reverse("training:course-create"), {
            "title": "Annual security awareness", "course_type": "awareness", "delivery": "elearning",
            "validity_months": 12,
        })
        course = TrainingCourse.objects.get()
        assert response.status_code == 302
        assert response.url == reverse("training:course-detail", args=[course.pk])
        assert course.created_by is not None

    def test_a_competency_is_created_with_its_courses(self, admin_client):
        course = activate(TrainingCourseFactory())
        group = GroupFactory()
        admin_client.post(reverse("training:competency-create"), {
            "name": "Security awareness", "required_for_groups": [group.pk], "satisfied_by": [course.pk],
        })
        competency = Competency.objects.get()
        assert list(competency.satisfied_by.all()) == [course]

    def test_a_campaign_takes_the_scopes_of_its_course(self, admin_client):
        scope = ScopeFactory()
        course = activate(TrainingCourseFactory())
        course.scopes.add(scope)
        admin_client.post(reverse("training:campaign-create"), {
            "name": "Awareness 2026", "course": course.pk,
            "due_date": (TODAY() + datetime.timedelta(days=20)).isoformat(),
        })
        assert list(TrainingCampaign.objects.get().scopes.all()) == [scope]


class TestActs:
    def test_the_trainer_records_completions(self, admin_client, running):
        campaign, users = running
        rows = {r.user_id: r for r in campaign.enrolments.all()}
        first, second = rows[users[0].pk], rows[users[1].pk]
        response = admin_client.post(reverse("training:campaign-record", args=[campaign.pk]), {
            f"row_{first.pk}": "on", f"completed_on_{first.pk}": TODAY().isoformat(), f"score_{first.pk}": "80",
            f"row_{second.pk}": "on", f"completed_on_{second.pk}": TODAY().isoformat(), f"score_{second.pk}": "20",
        })
        assert response.status_code == 302
        first.refresh_from_db()
        second.refresh_from_db()
        assert (first.status, first.channel) == (EnrolmentStatus.COMPLETED, EnrolmentChannel.TRAINER)
        assert second.status == EnrolmentStatus.FAILED

    def test_import_reads_a_dry_run_then_applies_on_confirmation(self, admin_client, running):
        campaign, users = running
        data = f"email,completed_on\n{users[0].email},{TODAY().isoformat()}\n".encode()
        url = reverse("training:campaign-import", args=[campaign.pk])
        response = admin_client.post(url, {"upload": SimpleUploadedFile("lms.csv", data, content_type="text/csv")})
        assert response.status_code == 200
        assert campaign.enrolments.filter(status=EnrolmentStatus.PENDING).count() == 2
        payload = response.context["payload"]
        response = admin_client.post(url, {"confirm": "1", "payload": payload, "file_name": "lms.csv"})
        assert response.status_code == 302
        row = campaign.enrolments.get(user=users[0])
        assert (row.status, row.channel, row.import_file_name) == (
            EnrolmentStatus.COMPLETED, EnrolmentChannel.IMPORT, "lms.csv",
        )

    def test_excuse_and_newcomers(self, admin_client, running):
        campaign, users = running
        row = campaign.enrolments.get(user=users[0])
        admin_client.post(reverse("training:enrolment-excuse", args=[row.pk]), {"reason": "Long absence"})
        row.refresh_from_db()
        assert row.status == EnrolmentStatus.EXCUSED
        response = admin_client.post(reverse("training:campaign-add-newcomers", args=[campaign.pk]))
        assert response.status_code == 302

    def test_self_attestation_from_my_trainings(self, running):
        campaign, users = running
        TrainingCourse.objects.filter(pk=campaign.course_id).update(allows_self_attestation=True)
        row = campaign.enrolments.get(user=users[0])
        other = campaign.enrolments.get(user=users[1])
        client = _client(users[0])
        page = client.get(reverse("training:my-trainings"))
        assert campaign.course.title in page.content.decode()
        assert client.post(reverse("training:self-attest", args=[other.pk])).status_code == 404
        client.post(reverse("training:self-attest", args=[row.pk]))
        row.refresh_from_db()
        assert row.channel == EnrolmentChannel.SELF


class TestMatrix:
    def test_the_export_guards_formulas(self, admin_client):
        user = UserFactory(first_name="=HYPERLINK(1)", last_name="x")
        group = GroupFactory()
        group.users.add(user)
        competency = CompetencyFactory(name="+cmd")
        competency.required_for_groups.add(group)
        competency.satisfied_by.add(TrainingCourseFactory())
        activate(competency)
        body = admin_client.get(reverse("training:matrix-export")).content.decode("utf-8-sig")
        assert "'=HYPERLINK" in body
        assert "MISSING" not in body
        assert "\n=" not in body and ",=" not in body and ",+" not in body


class TestTenancy:
    def test_records_of_another_scope_answer_404(self, running):
        campaign, _users = running
        mine, other = ScopeFactory(), ScopeFactory()
        campaign.scopes.add(other)
        campaign.course.scopes.add(other)
        user = _user("training.campaign.read", "training.campaign.update", "training.course.read", scopes=[mine])
        client = _client(user)
        assert client.get(reverse("training:campaign-detail", args=[campaign.pk])).status_code == 404
        assert client.get(reverse("training:campaign-record", args=[campaign.pk])).status_code == 404
        assert client.get(reverse("training:course-detail", args=[campaign.course.pk])).status_code == 404
        row = campaign.enrolments.first()
        assert client.get(reverse("training:enrolment-excuse", args=[row.pk])).status_code == 404
