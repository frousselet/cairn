# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Signal handlers that broadcast dashboard refresh events via Channels.

When any domain model is created, updated, or deleted, we notify all
connected dashboard WebSocket clients so they can refresh their counters
in real time.
"""

import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)

# All domain models whose changes should trigger a dashboard refresh.
_DASHBOARD_MODELS = None


def _get_dashboard_models():
    """Lazily import and return the set of models that affect the dashboard."""
    global _DASHBOARD_MODELS
    if _DASHBOARD_MODELS is not None:
        return _DASHBOARD_MODELS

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
        Indicator,
        IndicatorMeasurement,
        Issue,
        Objective,
        Role,
        Scope,
        Site,
        Stakeholder,
        SwotAnalysis,
    )
    from continuity.models import (
        ActivationLogEntry,
        BiaEntry,
        BusinessImpactAnalysis,
        ContinuityExercise,
        ContinuityPlan,
        PlanActivation,
    )
    from controls.models import Control, ControlTest, ControlTestRun
    from documents.models import (
        AcknowledgementCampaign,
        Policy,
        PolicyAcknowledgement,
        PolicyVersion,
    )
    from training.models import Competency, TrainingCampaign, TrainingCourse, TrainingEnrolment
    from risks.models import (
        Risk,
        RiskAcceptance,
        RiskAssessment,
        RiskCriteria,
        RiskTreatmentPlan,
        Threat,
        Vulnerability,
    )

    _DASHBOARD_MODELS = {
        # Governance
        Scope, Issue, Stakeholder, Objective, Role, Site, SwotAnalysis, Activity,
        Indicator, IndicatorMeasurement,
        # Assets
        EssentialAsset, SupportAsset, AssetDependency, AssetGroup,
        Supplier, SupplierDependency, SupplierType,
        # Risks
        RiskAssessment, Risk, RiskTreatmentPlan, RiskAcceptance,
        Threat, Vulnerability, RiskCriteria,
        # Compliance
        Framework, Requirement, ComplianceAssessment,
        ComplianceActionPlan, RequirementMapping,
        # Documents (the dashboard widget and the kanban acknowledgements)
        Policy, PolicyVersion, AcknowledgementCampaign, PolicyAcknowledgement,
        # Controls (the dashboard widget and the kanban tests and runs)
        Control, ControlTest, ControlTestRun,
        # Training (the dashboard widget and the kanban trainings)
        TrainingCourse, Competency, TrainingCampaign, TrainingEnrolment,
        # Continuity (the dashboard widget, the calendar and the kanban)
        BusinessImpactAnalysis, BiaEntry, ContinuityPlan, ContinuityExercise, PlanActivation,
        ActivationLogEntry,
    }
    return _DASHBOARD_MODELS


def _notify_dashboard():
    """Send a refresh event to the ``dashboard`` channel-layer group."""
    try:
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        async_to_sync(channel_layer.group_send)(
            "dashboard",
            {"type": "dashboard.refresh"},
        )
    except Exception:
        logger.debug("Failed to send dashboard refresh via channel layer", exc_info=True)


@receiver(post_save)
def on_model_save(sender, instance, **kwargs):
    """Broadcast dashboard refresh when a tracked model is saved."""
    if sender in _get_dashboard_models():
        _notify_dashboard()


@receiver(post_delete)
def on_model_delete(sender, instance, **kwargs):
    """Broadcast dashboard refresh when a tracked model is deleted."""
    if sender in _get_dashboard_models():
        _notify_dashboard()
