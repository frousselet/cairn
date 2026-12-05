# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""WebSocket consumer for real-time dashboard updates."""

import json
from datetime import timedelta

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.db.models import Count
from django.utils import timezone


class DashboardConsumer(AsyncWebsocketConsumer):
    """Push dashboard statistics to connected clients in real time.

    Clients connect to ``ws://<host>/ws/dashboard/``.  The consumer joins
    a ``dashboard`` channel-layer group so that any server-side code can
    trigger a refresh by sending::

        async_to_sync(channel_layer.group_send)(
            "dashboard", {"type": "dashboard.refresh"}
        )
    """

    GROUP_NAME = "dashboard"

    async def connect(self):
        user = self.scope.get("user")
        if user is None or user.is_anonymous:
            await self.close()
            return

        await self.channel_layer.group_add(self.GROUP_NAME, self.channel_name)
        await self.accept()

        # Send initial snapshot on connect.
        data = await self._build_dashboard_data(user)
        await self._send_json({"type": "dashboard.update", "data": data})

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.GROUP_NAME, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        """Handle client messages – currently only manual refresh requests."""
        if text_data:
            try:
                content = json.loads(text_data)
            except (json.JSONDecodeError, TypeError):
                return
            # A valid-JSON but non-object frame (123, [1], null, true, 1.5) has
            # no .get and would raise AttributeError, killing the live dashboard
            # socket with close code 1011.
            if not isinstance(content, dict):
                return
            if content.get("type") == "refresh":
                user = self.scope.get("user")
                if user and not user.is_anonymous:
                    data = await self._build_dashboard_data(user)
                    await self._send_json({"type": "dashboard.update", "data": data})

    # ── Group message handler ────────────────────────────────
    async def dashboard_refresh(self, event):
        """Called when *any* worker broadcasts a refresh to the group."""
        user = self.scope.get("user")
        if user and not user.is_anonymous:
            data = await self._build_dashboard_data(user)
            await self._send_json({"type": "dashboard.update", "data": data})

    async def _send_json(self, content):
        """Send a JSON-serialised message to the client."""
        await self.send(text_data=json.dumps(content))

    # ── Data builder ─────────────────────────────────────────
    @database_sync_to_async
    def _build_dashboard_data(self, user):  # noqa: C901
        """Return a JSON-serialisable dict mirroring GeneralDashboardView context."""
        from assets.models import (
            AssetDependency,
            AssetGroup,
            EssentialAsset,
            Supplier,
            SupplierDependency,
            SupplierType,
            SupportAsset,
        )
        from compliance.models import (
            ComplianceActionPlan,
            ComplianceAssessment,
            Framework,
            Requirement,
            RequirementMapping,
        )
        from context.models import (
            Activity,
            Issue,
            Objective,
            Role,
            Scope,
            Site,
            Stakeholder,
            SwotAnalysis,
        )
        from risks.models import (
            Risk,
            RiskAcceptance,
            RiskAssessment,
            RiskTreatmentPlan,
            Threat,
            Vulnerability,
        )

        from core.views import _filter_scoped, reachable_spof_detail

        today = timezone.localdate()

        # Through the one scope resolver, exactly as the page : a model filed
        # under the scopes of its parent (a risk under its assessment, a
        # requirement under its framework) is restricted like the others, so
        # the live refresh never shows another figure than the page.
        def filter_scoped(qs):
            return _filter_scoped(qs, user)

        def filter_scopes(qs):
            return _filter_scoped(qs, user)

        # ── Governance ───────────────────────────────────
        scopes = filter_scopes(Scope.objects.all())
        scope_count = scopes.count()
        issue_count = filter_scoped(Issue.objects.all()).count()
        stakeholder_count = filter_scoped(Stakeholder.objects.all()).count()
        objective_count = filter_scoped(Objective.objects.all()).count()
        role_count = filter_scoped(Role.objects.all()).count()
        site_count = filter_scoped(Site.objects.all()).count()
        mandatory_roles_no_user = (
            filter_scoped(Role.objects.filter(is_mandatory=True))
            .annotate(user_count=Count("assigned_users"))
            .filter(user_count=0)
            .count()
        )
        swot_count = filter_scoped(SwotAnalysis.objects.all()).count()
        activity_count = filter_scoped(Activity.objects.all()).count()
        critical_activities_no_owner = filter_scoped(
            Activity.objects.filter(criticality="critical", owner__isnull=True)
        ).count()

        # ── Assets ───────────────────────────────────────
        essential_count = filter_scoped(EssentialAsset.objects.all()).count()
        support_count = filter_scoped(SupportAsset.objects.all()).count()
        dependency_count = filter_scoped(AssetDependency.objects.all()).count()
        spof_count = sum(reachable_spof_detail(user).values())
        eol_count = filter_scoped(SupportAsset.objects.filter(
            end_of_life_date__lte=today, workflow_state="active"
        )).count()
        personal_data_count = filter_scoped(
            EssentialAsset.objects.filter(personal_data=True)
        ).count()
        supplier_count = filter_scoped(Supplier.objects.all()).count()
        expired_contract_count = filter_scoped(Supplier.objects.filter(
            contract_end_date__lt=today, status="active"
        )).count()
        supplier_dep_count = filter_scoped(SupplierDependency.objects.all()).count()
        supplier_spof_count = filter_scoped(SupplierDependency.objects.filter(
            is_single_point_of_failure=True
        )).count()
        # Supplier types are a configuration catalogue, filed under no scope.
        supplier_type_count = SupplierType.objects.count()
        group_count = filter_scoped(AssetGroup.objects.all()).count()

        # ── Risk management ──────────────────────────────
        risk_assessment_count = filter_scoped(RiskAssessment.objects.all()).count()
        risks = filter_scoped(Risk.objects.all())
        risk_count = risks.count()
        treatment_plan_count = filter_scoped(RiskTreatmentPlan.objects.all()).count()
        treatment_in_progress_count = filter_scoped(RiskTreatmentPlan.objects.filter(
            workflow_state="in_progress"
        )).count()
        critical_risk_count = risks.filter(priority="critical").count()
        acceptance_count = filter_scoped(
            RiskAcceptance.objects.filter(workflow_state="active")
        ).count()
        expiring_acceptance_count = filter_scoped(RiskAcceptance.objects.filter(
            workflow_state="active",
            valid_until__lte=today + timedelta(days=30),
            valid_until__gte=today,
        )).count()
        threat_count = filter_scoped(Threat.objects.all()).count()
        vulnerability_count = filter_scoped(Vulnerability.objects.all()).count()

        # ── Compliance ───────────────────────────────────
        # Same computation as the dashboard page render (shared service,
        # same first-10 active frameworks), so the live refresh never
        # overwrites the page value with a different number.
        from compliance.services import (
            active_frameworks_for_scoring,
            annotate_compliance_segments,
        )

        framework_count = filter_scoped(Framework.objects.all()).count()
        scored = annotate_compliance_segments(list(
            active_frameworks_for_scoring(filter_scoped(Framework.objects.all()))[:10]
        ))
        overall_compliance = (
            round(sum(fw.computed_compliance for fw in scored) / len(scored))
            if scored else 0
        )
        requirements = filter_scoped(Requirement.objects.all())
        requirement_count = requirements.count()
        non_compliant_count = requirements.filter(
            compliance_status__in=["major_non_conformity", "minor_non_conformity"]
        ).count()
        assessment_count = filter_scoped(ComplianceAssessment.objects.all()).count()
        action_plan_count = filter_scoped(ComplianceActionPlan.objects.all()).count()
        overdue_plan_count = filter_scoped(
            ComplianceActionPlan.objects.filter(target_date__lt=today).exclude(
                workflow_state__in=["completed", "cancelled"]
            )
        ).count()
        mapping_count = filter_scoped(RequirementMapping.objects.all()).count()

        # ── Alerts ───────────────────────────────────────
        alert_count = sum(
            1
            for v in [
                mandatory_roles_no_user,
                eol_count,
                non_compliant_count,
                overdue_plan_count,
                critical_risk_count,
                expired_contract_count,
                expiring_acceptance_count,
                critical_activities_no_owner,
            ]
            if v
        )

        return {
            # Governance
            "scope_count": scope_count,
            "issue_count": issue_count,
            "stakeholder_count": stakeholder_count,
            "objective_count": objective_count,
            "role_count": role_count,
            "site_count": site_count,
            "mandatory_roles_no_user": mandatory_roles_no_user,
            "swot_count": swot_count,
            "activity_count": activity_count,
            "critical_activities_no_owner": critical_activities_no_owner,
            # Assets
            "essential_count": essential_count,
            "support_count": support_count,
            "dependency_count": dependency_count,
            "spof_count": spof_count,
            "eol_count": eol_count,
            "personal_data_count": personal_data_count,
            "supplier_count": supplier_count,
            "expired_contract_count": expired_contract_count,
            "supplier_dep_count": supplier_dep_count,
            "supplier_spof_count": supplier_spof_count,
            "supplier_type_count": supplier_type_count,
            "group_count": group_count,
            # Risk management
            "risk_assessment_count": risk_assessment_count,
            "risk_count": risk_count,
            "treatment_plan_count": treatment_plan_count,
            "treatment_in_progress_count": treatment_in_progress_count,
            "critical_risk_count": critical_risk_count,
            "acceptance_count": acceptance_count,
            "expiring_acceptance_count": expiring_acceptance_count,
            "threat_count": threat_count,
            "vulnerability_count": vulnerability_count,
            # Compliance
            "framework_count": framework_count,
            "overall_compliance": overall_compliance,
            "requirement_count": requirement_count,
            "non_compliant_count": non_compliant_count,
            "assessment_count": assessment_count,
            "action_plan_count": action_plan_count,
            "overdue_plan_count": overdue_plan_count,
            "mapping_count": mapping_count,
            # Alerts
            "alert_count": alert_count,
        }


class NotificationConsumer(AsyncWebsocketConsumer):
    """Push per-user notification updates in real time.

    Clients connect to ``ws://<host>/ws/notifications/``. The consumer joins a
    per-user ``notifications_<pk>`` group; the notification service nudges it
    with ``{"type": "notification.new"}`` after a notification is created, and
    the consumer replies to the client with the fresh unread count.
    """

    async def connect(self):
        user = self.scope.get("user")
        if user is None or user.is_anonymous:
            await self.close()
            return
        self.group_name = f"notifications_{user.pk}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self._send_unread_count()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def notification_new(self, event):
        """Called when the notification service broadcasts to the user group."""
        await self._send_unread_count()

    async def _send_unread_count(self):
        user = self.scope.get("user")
        if user is None or user.is_anonymous:
            return
        count = await self._unread_count(user)
        await self.send(text_data=json.dumps(
            {"type": "notification.count", "unread": count}
        ))

    @database_sync_to_async
    def _unread_count(self, user):
        return user.notifications.filter(is_read=False).count()
