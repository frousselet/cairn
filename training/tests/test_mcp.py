# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The MCP surface of module 9 (README §6) : the same RG-TRN rules as the web
pages and the REST API, with the MCP client acting as the authenticated user."""
import datetime

import pytest

from accounts.tests.factories import GroupFactory, PermissionFactory, UserFactory
from context.tests.factories import ScopeFactory
from training.constants import CAMPAIGN_RUNNING, EnrolmentChannel, EnrolmentStatus
from training.models import TrainingCampaign
from training.tests.factories import CompetencyFactory, TrainingCampaignFactory, TrainingCourseFactory, activate, launch

pytestmark = pytest.mark.django_db

TODAY = datetime.date.today


@pytest.fixture(scope="module")
def server():
    from mcp.server import McpServer
    from mcp.tools import register_all_tools

    instance = McpServer()
    register_all_tools(instance)
    return instance


@pytest.fixture
def call(server):
    def _call(tool_name, user, /, **arguments):
        return server.get_tool(tool_name)["handler"](user, arguments)
    return _call


@pytest.fixture
def admin():
    return UserFactory(is_superuser=True)


def is_error(result):
    return isinstance(result, dict) and result.get("isError") is True


def restricted(codename, scope):
    user = UserFactory()
    group = GroupFactory()
    group.permissions.add(PermissionFactory(codename=codename))
    group.allowed_scopes.add(scope)
    group.users.add(user)
    return user


class TestCatalogueAndCampaign:
    def test_the_whole_flow(self, call, admin):
        course = call("create_training_course", admin, title="Awareness", validity_months=12)
        assert not is_error(course), course
        assert call("transition_training_course", admin, id=course["id"], target_state="active")["workflow_state"] == "active"
        people = UserFactory.create_batch(2)
        campaign = call(
            "create_training_campaign", admin, name="Awareness 2026", course_id=course["id"],
            due_date=(TODAY() + datetime.timedelta(days=10)).isoformat(),
            audience_user_ids=[str(u.pk) for u in people],
        )
        assert not is_error(campaign), campaign
        launched = call("transition_training_campaign", admin, id=campaign["id"], target_state=CAMPAIGN_RUNNING)
        assert launched["workflow_state"] == CAMPAIGN_RUNNING, launched
        frozen = call("update_training_campaign", admin, id=campaign["id"], audience_user_ids=[])
        assert is_error(frozen)
        rows = call("list_training_enrolments", admin, campaign_id=campaign["id"])
        assert rows["total"] == 2
        done = call("record_training_completion", admin, enrolment_id=rows["items"][0]["id"],
                    completed_on=TODAY().isoformat(), score=80)
        assert (done["status"], done["channel"]) == (EnrolmentStatus.COMPLETED, EnrolmentChannel.MCP)
        assert is_error(call("record_training_completion", admin, enrolment_id=rows["items"][0]["id"],
                             completed_on=TODAY().isoformat()))
        assert is_error(call("excuse_enrolment", admin, enrolment_id=rows["items"][1]["id"], reason=""))
        excused = call("excuse_enrolment", admin, enrolment_id=rows["items"][1]["id"], reason="Left the company")
        assert excused["status"] == EnrolmentStatus.EXCUSED
        progress = call("get_training_campaign_progress", admin, campaign_id=campaign["id"])
        assert progress["completion_rate"] == 100

    def test_a_campaign_takes_the_scopes_of_its_course(self, call, admin):
        scope = ScopeFactory()
        course = activate(TrainingCourseFactory())
        course.scopes.add(scope)
        result = call("create_training_campaign", admin, name="x", course_id=str(course.pk),
                      due_date=(TODAY() + datetime.timedelta(days=3)).isoformat())
        assert result["scopes"] == [str(scope.pk)]
        assert list(TrainingCampaign.objects.get().scopes.all()) == [scope]

    def test_import_dry_run_then_apply(self, call, admin):
        user = UserFactory()
        campaign = launch(TrainingCampaignFactory(), [user])
        csv_text = f"email,completed_on,score\n{user.email},{TODAY().isoformat()},40\nnobody@example.com,{TODAY().isoformat()},\n"
        dry = call("import_training_completions", admin, campaign_id=str(campaign.pk), csv_text=csv_text)
        assert dry["dry_run"] is True
        assert [line["outcome"] for line in dry["lines"]] == ["complete", "unknown_person"]
        assert campaign.enrolments.get().status == EnrolmentStatus.PENDING
        applied = call("import_training_completions", admin, campaign_id=str(campaign.pk), csv_text=csv_text, dry_run=False)
        assert applied["applied"] == 1
        row = campaign.enrolments.get()
        assert (row.status, row.channel) == (EnrolmentStatus.COMPLETED, EnrolmentChannel.MCP)

    def test_newcomers(self, call, admin):
        group = GroupFactory()
        first = UserFactory()
        group.users.add(first)
        campaign = TrainingCampaignFactory()
        campaign.audience_groups.add(group)
        launch(campaign)
        group.users.add(UserFactory())
        result = call("add_training_campaign_newcomers", admin, campaign_id=str(campaign.pk))
        assert result["added"] == 1 and result["counts"]["total"] == 2


class TestOwnTrainings:
    def test_a_person_lists_and_self_attests_their_own_enrolment_only(self, call):
        user, other = UserFactory(), UserFactory()
        campaign = launch(TrainingCampaignFactory(course=TrainingCourseFactory(allows_self_attestation=True)), [user, other])
        mine = call("list_my_trainings", user)
        assert [row["user_id"] for row in mine["pending"]] == [str(user.pk)]
        assert mine["pending"][0]["statement_to_confirm"]
        assert call("list_training_enrolments", user)["total"] == 1
        other_row = campaign.enrolments.get(user=other)
        assert is_error(call("self_attest_training", user, enrolment_id=str(other_row.pk)))
        done = call("self_attest_training", user, enrolment_id=mine["pending"][0]["id"])
        assert (done["status"], done["channel"]) == (EnrolmentStatus.COMPLETED, EnrolmentChannel.SELF)

    def test_my_competencies(self, call):
        user = UserFactory()
        group = GroupFactory()
        group.users.add(user)
        competency = CompetencyFactory()
        competency.required_for_groups.add(group)
        competency.satisfied_by.add(TrainingCourseFactory())
        activate(competency)
        mine = call("list_my_trainings", user)
        assert [(c["competency_id"], c["status"]) for c in mine["competencies"]] == [(str(competency.pk), "missing")]


class TestMatrixAndScopes:
    def test_the_matrix(self, call, admin):
        user = UserFactory()
        group = GroupFactory()
        group.users.add(user)
        competency = CompetencyFactory()
        competency.required_for_groups.add(group)
        competency.satisfied_by.add(TrainingCourseFactory())
        activate(competency)
        matrix = call("get_competency_matrix", admin, status="missing")
        assert [p["user_id"] for p in matrix["people"]] == [str(user.pk)]
        assert matrix["people"][0]["cells"][0]["competency_id"] == str(competency.pk)
        assert call("get_competency_matrix", admin, status="up_to_date")["people"] == []
        assert is_error(call("get_competency_matrix", admin, user_id="nope"))

    def test_the_records_of_another_scope_answer_as_unknown(self, call):
        mine, other = ScopeFactory(), ScopeFactory()
        campaign = launch(TrainingCampaignFactory(), [UserFactory()])
        campaign.scopes.add(other)
        reader = restricted("training.campaign.read", mine)
        assert is_error(call("get_training_campaign_progress", reader, campaign_id=str(campaign.pk)))
        assert call("list_training_enrolments", reader)["total"] == 0
        updater = restricted("training.campaign.update", mine)
        row = campaign.enrolments.get()
        refused = call("record_training_completion", updater, enrolment_id=str(row.pk), completed_on=TODAY().isoformat())
        assert is_error(refused)
