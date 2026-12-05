# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The REST API of module 9 (training), README §5."""
import datetime

import pytest
from rest_framework.test import APIClient

from accounts.tests.factories import GroupFactory, PermissionFactory, UserFactory
from context.tests.factories import ScopeFactory
from training.constants import CAMPAIGN_RUNNING, EnrolmentChannel, EnrolmentStatus
from training.models import TrainingCampaign, TrainingCourse
from training.tests.factories import CompetencyFactory, TrainingCampaignFactory, TrainingCourseFactory, activate, launch

pytestmark = pytest.mark.django_db

BASE = "/api/v1/training"
TODAY = datetime.date.today


def _rows(data):
    return data["data"] if isinstance(data, dict) else data


def _api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def admin():
    return UserFactory(is_superuser=True)


class TestCatalogue:
    def test_create_activate_and_list_a_course(self, admin):
        api = _api(admin)
        response = api.post(f"{BASE}/courses/", {"title": "Awareness", "validity_months": 12}, format="json")
        assert response.status_code == 201, response.data
        pk = response.data["id"]
        assert response.data["status"] == "draft"
        response = api.post(f"{BASE}/courses/{pk}/transition/", {"target_state": "active"}, format="json")
        assert response.status_code == 200, response.data
        assert api.get(f"{BASE}/courses/?status=active").data["meta"]["total_count"] == 1

    def test_a_competency_without_course_is_refused_activation(self, admin):
        competency = CompetencyFactory()
        competency.required_for_groups.add(GroupFactory())
        response = _api(admin).post(f"{BASE}/competencies/{competency.pk}/transition/", {"target_state": "active"}, format="json")
        assert response.status_code == 400

    def test_the_matrix_of_a_competency(self, admin):
        user = UserFactory()
        group = GroupFactory()
        group.users.add(user)
        competency = CompetencyFactory()
        competency.required_for_groups.add(group)
        competency.satisfied_by.add(TrainingCourseFactory())
        activate(competency)
        data = _api(admin).get(f"{BASE}/competencies/{competency.pk}/matrix/").data
        assert data["people"][0]["cells"][0]["status"] == "missing"
        whole = _api(admin).get(f"{BASE}/matrix/?status=missing").data
        assert [p["user"] for p in whole["people"]] == [str(user.pk)]
        assert _api(admin).get(f"{BASE}/matrix/?user_id=nope").status_code == 400
        assert _api(UserFactory()).get(f"{BASE}/matrix/").status_code == 403


class TestCampaign:
    def test_create_launch_record_and_close(self, admin):
        api = _api(admin)
        course = activate(TrainingCourseFactory())
        people = UserFactory.create_batch(2)
        response = api.post(f"{BASE}/campaigns/", {
            "name": "Awareness 2026", "course": str(course.pk),
            "due_date": (TODAY() + datetime.timedelta(days=10)).isoformat(),
            "audience_users": [str(u.pk) for u in people],
        }, format="json")
        assert response.status_code == 201, response.data
        pk = response.data["id"]
        assert api.post(f"{BASE}/campaigns/{pk}/transition/", {"target_state": CAMPAIGN_RUNNING}, format="json").status_code == 200
        frozen = api.patch(f"{BASE}/campaigns/{pk}/", {"audience_users": []}, format="json")
        assert frozen.status_code == 400
        rows = _rows(api.get(f"{BASE}/enrolments/?campaign_id={pk}").data)
        assert len(rows) == 2
        done = api.post(f"{BASE}/enrolments/{rows[0]['id']}/complete/", {"completed_on": TODAY().isoformat(), "score": 90}, format="json")
        assert done.status_code == 200, done.data
        assert (done.data["status"], done.data["channel"]) == (EnrolmentStatus.COMPLETED, EnrolmentChannel.API)
        again = api.post(f"{BASE}/enrolments/{rows[0]['id']}/complete/", {"completed_on": TODAY().isoformat()}, format="json")
        assert again.status_code == 400
        assert api.post(f"{BASE}/enrolments/{rows[1]['id']}/excuse/", {"reason": ""}, format="json").status_code == 400

    def test_import_dry_run_then_apply(self, admin):
        user = UserFactory()
        campaign = launch(TrainingCampaignFactory(), [user])
        api = _api(admin)
        csv_text = f"email,completed_on\n{user.email},{TODAY().isoformat()}\n"
        dry = api.post(f"{BASE}/campaigns/{campaign.pk}/import/", {"csv_text": csv_text}, format="json")
        assert dry.status_code == 200, dry.data
        assert dry.data["dry_run"] is True and dry.data["summary"]["complete"] == 1
        assert campaign.enrolments.get().status == EnrolmentStatus.PENDING
        applied = api.post(f"{BASE}/campaigns/{campaign.pk}/import/", {"csv_text": csv_text, "dry_run": False}, format="json")
        assert applied.data["applied"] == 1
        assert campaign.enrolments.get().status == EnrolmentStatus.COMPLETED

    def test_a_campaign_takes_the_scopes_of_its_course(self, admin):
        scope = ScopeFactory()
        course = activate(TrainingCourseFactory())
        course.scopes.add(scope)
        response = _api(admin).post(f"{BASE}/campaigns/", {
            "name": "x", "course": str(course.pk), "due_date": (TODAY() + datetime.timedelta(days=3)).isoformat(),
        }, format="json")
        assert response.status_code == 201
        assert list(TrainingCampaign.objects.get().scopes.all()) == [scope]


class TestEnrolments:
    def test_a_person_reads_and_self_attests_their_own_row_only(self):
        user, other = UserFactory(), UserFactory()
        campaign = launch(TrainingCampaignFactory(course=TrainingCourseFactory(allows_self_attestation=True)), [user, other])
        api = _api(user)
        rows = _rows(api.get(f"{BASE}/enrolments/mine/").data)
        assert [str(r["user"]) for r in rows] == [str(user.pk)]
        assert len(_rows(api.get(f"{BASE}/enrolments/").data)) == 1
        other_row = campaign.enrolments.get(user=other)
        assert api.post(f"{BASE}/enrolments/{other_row.pk}/self-attest/").status_code == 404
        assert api.post(f"{BASE}/enrolments/{other_row.pk}/complete/", {"completed_on": TODAY().isoformat()}, format="json").status_code == 403
        own = campaign.enrolments.get(user=user)
        response = api.post(f"{BASE}/enrolments/{own.pk}/self-attest/")
        assert response.status_code == 200
        assert response.data["channel"] == EnrolmentChannel.SELF

    def test_the_rows_of_another_scope_are_not_read(self):
        mine, other = ScopeFactory(), ScopeFactory()
        campaign = launch(TrainingCampaignFactory(), [UserFactory()])
        campaign.scopes.add(other)
        reader = UserFactory()
        group = GroupFactory()
        group.permissions.add(PermissionFactory(codename="training.campaign.read"))
        group.allowed_scopes.add(mine)
        group.users.add(reader)
        api = _api(reader)
        assert len(_rows(api.get(f"{BASE}/enrolments/").data)) == 0
        assert api.get(f"{BASE}/campaigns/{campaign.pk}/").status_code == 404
        assert TrainingCourse.objects.exists()
