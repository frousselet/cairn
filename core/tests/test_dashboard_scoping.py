# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The home dashboard shows a user limited to scopes only the data of their scopes.

Each figure, list and matrix of the page and of its live refresh (the
WebSocket consumer) is checked with the same dataset : one record of each kind
filed under the reader's scope, one under another scope. A figure read off the
whole instance would count two.
"""

from unittest.mock import patch

import pytest
from django.test import Client
from django.urls import reverse

from accounts.tests.factories import GroupFactory, UserFactory
from assets.models import AssetGroup
from assets.tests.factories import (
    DependencyFactory,
    EssentialAssetFactory,
    SupplierDependencyFactory,
    SupplierFactory,
    SupportAssetFactory,
)
from compliance.tests.factories import FrameworkFactory, MappingFactory, RequirementFactory
from context.tests.factories import IndicatorFactory, ScopeFactory, SiteFactory
from core.consumers import DashboardConsumer
from core.views import dashboard_risk_criteria, reachable_spof_detail
from risks.models import RiskAcceptance
from risks.tests.factories import (
    RiskAcceptanceFactory,
    RiskAssessmentFactory,
    RiskCriteriaFactory,
    RiskFactory,
    RiskTreatmentPlanFactory,
    ThreatFactory,
    VulnerabilityFactory,
)

pytestmark = pytest.mark.django_db

# Every figure the dataset below puts once in each scope.
SCOPED_COUNTS = [
    "site_count",
    "essential_count",
    "support_count",
    "dependency_count",
    "personal_data_count",
    "supplier_count",
    "supplier_dep_count",
    "supplier_spof_count",
    "group_count",
    "risk_count",
    "treatment_plan_count",
    "critical_risk_count",
    "acceptance_count",
    "threat_count",
    "vulnerability_count",
    "requirement_count",
    "non_compliant_count",
    "mapping_count",
]

# What each scope holds of each figure : one, but two requirements and two
# mappings (a mapping creates its inverse).
PER_SCOPE = {key: 1 for key in SCOPED_COUNTS} | {"requirement_count": 2, "mapping_count": 2}


def _populate(scope):
    """One record of each kind filed under ``scope``; returns the named ones."""
    essential = EssentialAssetFactory(scope=scope, personal_data=True)
    support = SupportAssetFactory(scope=scope)
    DependencyFactory(essential_asset=essential, support_asset=support)
    supplier = SupplierFactory(scope=scope)
    SupplierDependencyFactory(
        support_asset=support, supplier=supplier, is_single_point_of_failure=True,
    )
    group = AssetGroup.objects.create(name=f"Group {scope.pk}")
    group.scopes.add(scope)
    SiteFactory(scopes=[scope])
    assessment = RiskAssessmentFactory(scope=scope)
    risk = RiskFactory(assessment=assessment, priority="critical")
    RiskTreatmentPlanFactory(risk=risk)
    acceptance = RiskAcceptanceFactory(risk=risk)
    RiskAcceptance.objects.filter(pk=acceptance.pk).update(workflow_state="active")
    ThreatFactory(scopes=[scope])
    VulnerabilityFactory(scopes=[scope])
    framework = FrameworkFactory()
    framework.scopes.add(scope)
    requirement = RequirementFactory(
        framework=framework, compliance_status="major_non_conformity",
    )
    # A mapping joins two frameworks : the second one is filed under the
    # same scope, so each scope holds two requirements.
    target_framework = FrameworkFactory()
    target_framework.scopes.add(scope)
    MappingFactory(
        source_requirement=requirement,
        target_requirement=RequirementFactory(framework=target_framework),
    )
    indicator = IndicatorFactory(scopes=[scope], status="active")
    return {"risk": risk, "indicator": indicator, "assessment": assessment}


@pytest.fixture
def two_scopes():
    mine, other = ScopeFactory(), ScopeFactory()
    return mine, _populate(mine), other, _populate(other)


@pytest.fixture
def reader(two_scopes):
    mine = two_scopes[0]
    user = UserFactory()
    group = GroupFactory()
    group.allowed_scopes.add(mine)
    group.users.add(user)
    return user


def _page_context(user):
    client = Client()
    client.force_login(user)
    response = client.get(reverse("home"))
    assert response.status_code == 200
    return response.context


def _live_data(user):
    return DashboardConsumer._build_dashboard_data.__wrapped__(DashboardConsumer(), user)


class TestPage:
    @pytest.mark.parametrize("key", SCOPED_COUNTS)
    def test_count_holds_only_the_readers_scope(self, reader, key):
        assert _page_context(reader)[key] == PER_SCOPE[key]

    @pytest.mark.parametrize("key", SCOPED_COUNTS)
    def test_superuser_still_counts_every_scope(self, two_scopes, key):
        assert _page_context(UserFactory(is_superuser=True))[key] == 2 * PER_SCOPE[key]

    def test_priority_risks_name_only_the_readers_risks(self, reader, two_scopes):
        _mine, mine_data, _other, other_data = two_scopes
        listed = _page_context(reader)["priority_risks"]
        assert [r.pk for r in listed] == [mine_data["risk"].pk]

    @pytest.mark.parametrize("superuser, expected", [(False, 1), (True, 2)])
    def test_matrix_counts_only_the_readers_risks(self, reader, superuser, expected):
        from risks.models import Risk

        Risk.objects.update(current_likelihood=3, current_impact=3)
        user = UserFactory(is_superuser=True) if superuser else reader
        matrix = _page_context(user)["matrix_current"]
        assert sum(c["count"] for row in matrix["rows"] for c in row["cells"]) == expected

    def test_indicator_choices_hold_only_the_readers_indicators(self, reader, two_scopes):
        _mine, mine_data, _other, _other_data = two_scopes
        available = list(_page_context(reader)["available_indicators"])
        assert available == [mine_data["indicator"]]

    def test_indicator_of_another_scope_leaves_its_widget_empty(self, reader, two_scopes):
        other_indicator = two_scopes[3]["indicator"]
        reader.dashboard_layout = [{
            "key": "i1", "id": "indicator", "size": "1x1", "visible": True,
            "zone": "main", "params": {"indicator": str(other_indicator.pk), "show_chart": False},
        }]
        reader.save(update_fields=["dashboard_layout"])
        widget = next(
            w for w in _page_context(reader)["dashboard_widgets"] if w["key"] == "i1"
        )
        assert widget["slot"] is None
        assert widget["has_data"] is False

    def test_indicators_partial_holds_only_the_readers_indicators(self, reader, two_scopes):
        _mine, mine_data, _other, other_data = two_scopes
        reader.dashboard_indicators = [str(mine_data["indicator"].pk), str(other_data["indicator"].pk)]
        reader.save(update_fields=["dashboard_indicators"])
        client = Client()
        client.force_login(reader)
        ctx = client.get(reverse("dashboard-indicators-partial")).context
        slots = [s for s in ctx["dashboard_indicator_slots"] if s]
        assert len(slots) == 1
        assert list(ctx["available_indicators"]) == [mine_data["indicator"]]


class TestLiveRefresh:
    @pytest.mark.parametrize("key", SCOPED_COUNTS)
    def test_count_holds_only_the_readers_scope(self, reader, key):
        assert _live_data(reader)[key] == PER_SCOPE[key]

    def test_agrees_with_the_page(self, reader):
        page, live = _page_context(reader), _live_data(reader)
        for key in SCOPED_COUNTS + ["spof_count", "scope_count"]:
            assert live[key] == page[key], key


class TestSinglePointsOfFailure:
    def _flag_every_dependency(self):
        from assets.models import (
            AssetDependency,
            SiteAssetDependency,
            SiteSupplierDependency,
            SupplierDependency,
        )

        def results(model):
            return [{"id": str(pk), "is_spof": True} for pk in model.objects.values_list("pk", flat=True)]

        return {
            "asset_dependencies": results(AssetDependency),
            "supplier_dependencies": results(SupplierDependency),
            "site_asset_dependencies": results(SiteAssetDependency),
            "site_supplier_dependencies": results(SiteSupplierDependency),
        }

    def test_counts_only_the_dependencies_the_reader_reaches(self, reader):
        flagged = self._flag_every_dependency()
        with patch("core.views.SpofDetector.detect_all", return_value=flagged):
            detail = reachable_spof_detail(reader)
        assert detail == {"asset": 1, "supplier": 1, "site_asset": 0, "site_supplier": 0}

    def test_superuser_counts_every_dependency(self, two_scopes):
        flagged = self._flag_every_dependency()
        with patch("core.views.SpofDetector.detect_all", return_value=flagged):
            detail = reachable_spof_detail(UserFactory(is_superuser=True))
        assert detail["asset"] == 2
        assert detail["supplier"] == 2


class TestMatrixCriteria:
    def test_default_criteria_of_another_scope_is_not_used(self, reader, two_scopes):
        RiskCriteriaFactory(scope=two_scopes[2], is_default=True)
        assert dashboard_risk_criteria(reader) is None

    def test_criteria_the_reader_reaches(self, reader, two_scopes):
        RiskCriteriaFactory(scope=two_scopes[2], is_default=True)
        mine = RiskCriteriaFactory(scope=two_scopes[0])
        assert dashboard_risk_criteria(reader) == mine

    def test_criteria_named_by_the_readers_assessment(self, reader, two_scopes):
        # Filed under another scope, but used by an assessment of the reader.
        named = RiskCriteriaFactory(scope=two_scopes[2])
        assessment = two_scopes[1]["assessment"]
        assessment.risk_criteria = named
        assessment.save(update_fields=["risk_criteria"])
        assert dashboard_risk_criteria(reader) == named

    def test_default_comes_first(self, reader, two_scopes):
        RiskCriteriaFactory(scope=two_scopes[0])
        default = RiskCriteriaFactory(scope=two_scopes[0], is_default=True)
        assert dashboard_risk_criteria(reader) == default

    def test_superuser_keeps_the_instance_default(self, two_scopes):
        default = RiskCriteriaFactory(scope=two_scopes[2], is_default=True)
        assert dashboard_risk_criteria(UserFactory(is_superuser=True)) == default


class TestOverdueActionPlans:
    """The page and its live refresh agree on what an overdue action plan is."""

    @pytest.fixture
    def plans(self):
        from datetime import timedelta

        from django.utils import timezone

        from compliance.models import ComplianceActionPlan
        from compliance.tests.factories import ComplianceActionPlanFactory

        past = timezone.localdate() - timedelta(days=10)
        for state in ("to_implement", "validated", "closed", "cancelled", "archived"):
            plan = ComplianceActionPlanFactory(target_date=past)
            ComplianceActionPlan.objects.filter(pk=plan.pk).update(workflow_state=state)
        # Not overdue : its target date is still ahead.
        ComplianceActionPlanFactory()

    def test_exits_of_the_lifecycle_are_not_overdue(self, plans):
        superuser = UserFactory(is_superuser=True)
        assert _page_context(superuser)["overdue_plan_count"] == 2
        assert _live_data(superuser)["overdue_plan_count"] == 2
