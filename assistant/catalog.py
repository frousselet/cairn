# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""Curated allowlist of read-only MCP tools the assistant may invoke.

The catalog is hard-coded on purpose: even if the MCP registry grows or
changes, the assistant can never reach a tool that is not listed here, and
every listed tool is strictly read-only (``list_*`` / ``get_*``). Permission
checks are NOT re-declared here; they are enforced by the ``@require_perm``
decorators already wrapping each MCP tool handler.
"""

from dataclasses import dataclass

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

READ_ONLY_PREFIXES = ("list_", "get_", "semantic_search_")


@dataclass(frozen=True)
class ToolSpec:
    name: str
    label: object  # lazy translation
    icon: str
    signature: str  # one-line description injected in the routing prompt
    allowed_args: frozenset
    title_fields: tuple = ("reference", "name")
    subtitle_field: str = "status"
    # Extra record fields kept when feeding results back to the model.
    summary_fields: tuple = ()
    # Detail route reversed with the record id, or None when no page exists.
    detail_route: str = None
    # Record key holding the pk used for the URL (defaults to "id"; lets
    # child records without a detail page link to their parent object).
    url_pk_field: str = "id"

    def record_url(self, record):
        if not self.detail_route:
            return ""
        pk = record.get(self.url_pk_field)
        if not pk:
            return ""
        try:
            return reverse(self.detail_route, kwargs={"pk": pk})
        except Exception:
            return ""

    def record_title(self, record):
        parts = [str(record.get(f) or "").strip() for f in self.title_fields]
        return " ".join(p for p in parts if p)

    def record_subtitle(self, record):
        if not self.subtitle_field:
            return ""
        value = record.get(self.subtitle_field)
        return str(value).replace("_", " ") if value else ""

    def build_card(self, record):
        return {
            "title": self.record_title(record) or str(record.get("id", "")),
            "subtitle": self.record_subtitle(record),
            "url": self.record_url(record),
            "icon": self.icon,
        }

    def compact_record(self, record):
        """Reduce a record to the fields the model needs for the next round."""
        keep = ("id",) + self.title_fields
        if self.subtitle_field:
            keep += (self.subtitle_field,)
        keep += self.summary_fields
        return {k: record[k] for k in keep if record.get(k) not in (None, "")}


def _spec(name, label, icon, signature, args, **kwargs):
    return ToolSpec(
        name=name,
        label=label,
        icon=icon,
        signature=signature,
        allowed_args=frozenset(args),
        **kwargs,
    )


_SPECS = [
    # Management review (ISO 27001:2022 clause 9.3)
    _spec(
        "list_management_reviews",
        _("Management reviews"),
        "bi-clipboard-data",
        "list_management_reviews(status: planned|in_preparation|held|closed|cancelled, scope_id, limit):"
        " management reviews, newest first",
        ("status", "scope_id", "limit", "offset"),
        title_fields=("reference", "title"),
        summary_fields=("held_date", "planned_date"),
        detail_route="reports:management-review-detail",
    ),
    _spec(
        "get_management_review",
        _("Management reviews"),
        "bi-clipboard-data",
        "get_management_review(id): one management review with decision and change counts",
        ("id",),
        title_fields=("reference", "title"),
        summary_fields=("held_date", "summary"),
        detail_route="reports:management-review-detail",
    ),
    _spec(
        "list_management_review_decisions",
        _("Decisions"),
        "bi-check2-square",
        "list_management_review_decisions(review_id, status: pending|ongoing|completed|cancelled, limit):"
        " decisions recorded during a management review",
        ("review_id", "status", "limit", "offset"),
        title_fields=("reference", "title"),
        summary_fields=("due_date", "priority", "category"),
        detail_route="reports:decision-detail",
    ),
    _spec(
        "list_isms_changes",
        _("ISMS changes"),
        "bi-arrow-repeat",
        "list_isms_changes(review_id, limit): ISMS changes decided during management reviews",
        ("review_id", "limit", "offset"),
        title_fields=("reference", "title"),
        summary_fields=("change_type", "target_date"),
        detail_route="reports:management-review-detail",
        url_pk_field="review",
    ),
    # Risks
    _spec(
        "list_risks",
        _("Risks"),
        "bi-radioactive",
        "list_risks(search, status: identified|analyzed|evaluated|treatment_planned|treatment_in_progress"
        "|treated|accepted|closed|monitoring, priority, limit): risk register entries",
        ("search", "status", "priority", "assessment_id", "limit", "offset"),
        summary_fields=("current_risk_level", "treatment_decision"),
        detail_route="risks:risk-detail",
    ),
    _spec(
        "get_risk",
        _("Risks"),
        "bi-radioactive",
        "get_risk(id): one risk with its likelihood, impact and treatment details",
        ("id",),
        summary_fields=("current_risk_level", "treatment_decision"),
        detail_route="risks:risk-detail",
    ),
    _spec(
        "list_risk_treatment_plans",
        _("Treatment Plans"),
        "bi-bandaid",
        "list_risk_treatment_plans(search, status: planned|in_progress|completed|cancelled|overdue,"
        " risk_id, limit): risk treatment plans",
        ("search", "status", "risk_id", "limit", "offset"),
        summary_fields=("treatment_type",),
        detail_route="risks:treatment-plan-detail",
    ),
    _spec(
        "list_risk_acceptances",
        _("Risk acceptances"),
        "bi-check-circle",
        "list_risk_acceptances(risk_id, status: active|expired|revoked|renewed, limit): risk acceptances",
        ("risk_id", "status", "limit", "offset"),
        title_fields=("reference",),
        summary_fields=("valid_until",),
        detail_route="risks:acceptance-detail",
    ),
    # Compliance
    _spec(
        "list_action_plans",
        _("Action Plans"),
        "bi-card-checklist",
        "list_action_plans(search, status: new|to_define|to_validate|to_implement|"
        "implementation_to_validate|validated|closed|cancelled, priority: low|medium|high|critical,"
        " limit): compliance action plans",
        ("search", "status", "priority", "limit", "offset"),
        summary_fields=("target_date",),
        detail_route="compliance:action-plan-detail",
    ),
    _spec(
        "get_action_plan",
        _("Action Plans"),
        "bi-card-checklist",
        "get_action_plan(id): one action plan with its remediation details",
        ("id",),
        summary_fields=("target_date",),
        detail_route="compliance:action-plan-detail",
    ),
    _spec(
        "list_compliance_assessments",
        _("Compliance Assessments"),
        "bi-clipboard-check",
        "list_compliance_assessments(search, status: draft|planned|in_progress|completed|closed"
        "|cancelled, limit): compliance assessments (audits)",
        ("search", "status", "limit", "offset"),
        summary_fields=("overall_compliance_level",),
        detail_route="compliance:assessment-detail",
    ),
    _spec(
        "list_frameworks",
        _("Frameworks"),
        "bi-journal-check",
        "list_frameworks(search, status: draft|active|under_review|deprecated|archived, limit):"
        " compliance frameworks and standards",
        ("search", "status", "type", "category", "limit", "offset"),
        detail_route="compliance:framework-detail",
    ),
    _spec(
        "list_requirements",
        _("Requirements"),
        "bi-list-check",
        "list_requirements(requirement_number, search, framework_id, compliance_status, type,"
        " priority, limit): framework requirements / controls. For an exact control code such"
        " as ISO 27001 Annex A 'A.5.3', use requirement_number='A.5.3' (exact match); use"
        " search only for free text (matches reference, number, name and description).",
        ("requirement_number", "search", "framework_id", "section_id", "compliance_status",
         "type", "category", "priority", "status", "limit", "offset"),
        title_fields=("requirement_number", "name"),
        subtitle_field="compliance_status",
        summary_fields=("reference", "description", "guidance"),
        detail_route="compliance:requirement-detail",
    ),
    _spec(
        "get_requirement",
        _("Requirements"),
        "bi-list-check",
        "get_requirement(id): one requirement / control with its full text, guidance and"
        " compliance status",
        ("id",),
        title_fields=("requirement_number", "name"),
        subtitle_field="compliance_status",
        summary_fields=("reference", "description", "guidance"),
        detail_route="compliance:requirement-detail",
    ),
    _spec(
        "semantic_search_requirements",
        _("Requirements"),
        "bi-stars",
        "semantic_search_requirements(query, limit): find framework requirements / controls by"
        " MEANING (embeddings), across languages. Use this for conceptual or topic questions"
        " (e.g. 'separation of duties', 'sauvegarde des donnees', 'remote access') instead of"
        " list_requirements search; 'query' is the topic in the user's own words.",
        ("query", "limit"),
        title_fields=("requirement_number", "name"),
        subtitle_field="compliance_status",
        summary_fields=("reference", "description", "guidance"),
        detail_route="compliance:requirement-detail",
    ),
    _spec(
        "get_framework_compliance_summary",
        _("Frameworks"),
        "bi-journal-check",
        "get_framework_compliance_summary(id): compliance rate and status distribution for one framework",
        ("id",),
    ),
    # Context
    _spec(
        "list_indicators",
        _("Indicators"),
        "bi-speedometer2",
        "list_indicators(search, status: active|inactive|draft, indicator_type: organizational"
        "|technical, limit): performance and security indicators",
        ("search", "status", "indicator_type", "limit", "offset"),
        detail_route="context:indicator-detail",
    ),
    _spec(
        "list_indicator_measurements",
        _("Measurements"),
        "bi-graph-up",
        "list_indicator_measurements(indicator_id, limit): measurements recorded for one indicator",
        ("indicator_id", "limit", "offset"),
        title_fields=("value",),
        subtitle_field="recorded_at",
        detail_route="context:indicator-detail",
        url_pk_field="indicator_id",
    ),
    _spec(
        "list_issues",
        _("Issues"),
        "bi-exclamation-diamond",
        "list_issues(search, type: internal|external, status: identified|active|monitored|closed,"
        " limit): internal and external issues",
        ("search", "type", "category", "status", "limit", "offset"),
        detail_route="context:issue-detail",
    ),
    _spec(
        "list_objectives",
        _("Objectives"),
        "bi-flag",
        "list_objectives(search, category, status: draft|active|achieved|not_achieved|cancelled,"
        " limit): information security objectives. A completed / met objective has status"
        " 'achieved' (100%); 'not_achieved' means finished but the target was missed."
        " 'owner_name' is the person responsible.",
        ("search", "category", "type", "status", "limit", "offset"),
        summary_fields=("owner_name",),
        detail_route="context:objective-detail",
    ),
    _spec(
        "list_scopes",
        _("Scopes"),
        "bi-bullseye",
        "list_scopes(search, limit): organizational scopes / perimeters, with the names of"
        " their managers (the users responsible for each scope)",
        ("search", "workflow_state", "limit", "offset"),
        subtitle_field="workflow_state",
        summary_fields=("manager_names",),
        detail_route="context:scope-detail",
    ),
    _spec(
        "list_sites",
        _("Sites"),
        "bi-geo-alt",
        "list_sites(search, type, limit): physical sites / premises / locations. The 'address'"
        " field carries the postal address of each site.",
        ("search", "type", "workflow_state", "parent_site_id", "limit", "offset"),
        subtitle_field="workflow_state",
        summary_fields=("address", "description"),
        detail_route="assets:site-detail",
    ),
    _spec(
        "list_activitys",
        _("Activities"),
        "bi-diagram-3",
        "list_activitys(search, criticality: low|medium|high|critical, type,"
        " status: active|inactive|planned, limit): the organization's own internal business"
        " activities and processes (e.g. production, billing), NOT a supplier's line of business.",
        ("search", "type", "criticality", "status", "limit", "offset"),
        summary_fields=("description", "criticality", "type", "owner_name"),
        detail_route="context:activity-detail",
    ),
    _spec(
        "list_stakeholders",
        _("Stakeholders"),
        "bi-people",
        "list_stakeholders(search, type, category, status, limit): interested parties /"
        " stakeholders (the people and organizations with a stake in the ISMS)",
        ("search", "type", "category", "status", "limit", "offset"),
        summary_fields=("description", "type", "category", "influence_level", "interest_level"),
        detail_route="context:stakeholder-detail",
    ),
    _spec(
        "list_swot_analysiss",
        _("SWOT analyses"),
        "bi-grid-3x3-gap",
        "list_swot_analysiss(search, limit): SWOT analyses (strengths, weaknesses, opportunities,"
        " threats)",
        ("search", "workflow_state", "limit", "offset"),
        subtitle_field="workflow_state",
        summary_fields=("analysis_date",),
        detail_route="context:swot-detail",
    ),
    # Assets
    _spec(
        "list_suppliers",
        _("Suppliers"),
        "bi-truck",
        "list_suppliers(search, criticality: low|medium|high|critical, status: active"
        "|under_evaluation|suspended|archived, expired: true, limit): suppliers and service"
        " providers (companies). 'type_name' is the supplier's category and 'description'"
        " explains its activity / what it does. Use this (not list_activitys) for the line of"
        " business of a named company. Pass expired=true for suppliers whose contract has expired.",
        ("search", "type", "criticality", "status", "expired", "limit", "offset"),
        summary_fields=("type_name", "description", "criticality", "country",
                        "contract_end_date", "is_contract_expired", "owner_name"),
        detail_route="assets:supplier-detail",
    ),
    _spec(
        "list_essential_assets",
        _("Essential Assets"),
        "bi-gem",
        "list_essential_assets(search, type: business_process|information, status: identified"
        "|active|under_review|decommissioned, limit): essential assets (processes, information)."
        " 'owner_name' is the person responsible.",
        ("search", "type", "category", "status", "limit", "offset"),
        summary_fields=("owner_name",),
        detail_route="assets:essential-asset-detail",
    ),
    _spec(
        "list_support_assets",
        _("Support Assets"),
        "bi-hdd-network",
        "list_support_assets(search, type: hardware|software|network|person|service|paper,"
        " status: in_stock|deployed|active|under_maintenance|decommissioned|disposed, limit):"
        " support assets (IT infrastructure). 'owner_name' is the person responsible.",
        ("search", "type", "category", "status", "environment", "limit", "offset"),
        summary_fields=("owner_name",),
        detail_route="assets:support-asset-detail",
    ),
    _spec(
        "list_supplier_requirements",
        _("Supplier requirements"),
        "bi-list-check",
        "list_supplier_requirements(supplier_id, compliance_status: not_assessed|compliant"
        "|partially_compliant|non_compliant, limit): requirements placed on a supplier. Find the"
        " supplier with list_suppliers (step 1), pass its id as supplier_id (step 2).",
        ("supplier_id", "compliance_status", "search", "limit", "offset"),
        title_fields=("title",),
        subtitle_field="compliance_status",
        summary_fields=("description",),
        detail_route="assets:supplier-detail",
        url_pk_field="supplier_id",
    ),
    _spec(
        "list_supplier_dependencys",
        _("Supplier dependencies"),
        "bi-diagram-2",
        "list_supplier_dependencys(support_asset_id, supplier_id, criticality, limit): suppliers"
        " a support asset depends on. Find the asset with list_support_assets (step 1), pass its"
        " id as support_asset_id (step 2); 'supplier_name' is the supplier.",
        ("support_asset_id", "supplier_id", "dependency_type", "criticality", "limit", "offset"),
        title_fields=("supplier_name",),
        subtitle_field="criticality",
        summary_fields=("supplier_name", "support_asset_name", "dependency_type"),
        detail_route="assets:supplier-detail",
        url_pk_field="supplier_id",
    ),
    # Incidents (module 6)
    # `workflow_state` is the subtitle rather than the default `status`: the
    # governed entities of this module carry no duplicate status column, their
    # step *is* their state. The one exception is the response action, a plain
    # child row with a real `status`. Signatures are kept terse on purpose: the
    # whole block is injected verbatim into every routing prompt.
    _spec(
        "list_incidents",
        _("Incidents"),
        "bi-fire",
        "list_incidents(search, severity: low|medium|high|critical, category,"
        " workflow_state, personal_data_involved, is_significant, limit):"
        " the security incident register.",
        ("search", "severity", "category", "detection_source", "tlp", "is_exercise",
         "personal_data_involved", "is_significant", "workflow_state",
         "incident_manager_id", "response_plan_id", "parent_incident_id",
         "limit", "offset"),
        title_fields=("reference", "title"),
        subtitle_field="workflow_state",
        summary_fields=("severity", "category", "detected_at", "closed_at",
                        "incident_manager_name", "personal_data_involved"),
        detail_route="incidents:incident-detail",
    ),
    _spec(
        "get_incident",
        _("Incidents"),
        "bi-fire",
        "get_incident(id): one incident with its narrative, impacts, response"
        " stamps and NIS2 verdicts",
        ("id",),
        title_fields=("reference", "title"),
        subtitle_field="workflow_state",
        summary_fields=("severity", "summary", "detected_at", "awareness_at",
                        "contained_at", "recovered_at", "closed_at",
                        "incident_manager_name"),
        detail_route="incidents:incident-detail",
    ),
    _spec(
        "list_security_events",
        _("Security events"),
        "bi-broadcast",
        "list_security_events(search, event_class: event|weakness|incident, triage_decision, workflow_state, limit): reported occurrences, before anyone decides whether they are incidents.",
        ("search", "event_class", "category", "detection_source", "is_anonymous",
         "triage_decision", "workflow_state", "incident_id",
         "reported_by_supplier_id", "limit", "offset"),
        title_fields=("reference", "title"),
        subtitle_field="workflow_state",
        summary_fields=("event_class", "triage_decision", "detected_at",
                        "reported_at", "incident_reference"),
        detail_route="incidents:event-detail",
    ),
    _spec(
        "list_incident_notifications",
        _("Notification obligations"),
        "bi-hourglass-split",
        "list_incident_notifications(incident_id, regime, decision: undecided|required|not_required, workflow_state, limit): what an incident owes and by when ('due_at', 'is_overdue').",
        ("incident_id", "regime", "recipient_kind", "decision", "channel",
         "source", "workflow_state", "authority_id", "template_id",
         "no_fixed_deadline", "search", "limit", "offset"),
        title_fields=("reference",),
        subtitle_field="workflow_state",
        summary_fields=("regime", "recipient_display", "authority_name",
                        "due_at", "is_overdue", "sent_at", "was_filed_late",
                        "incident_reference"),
        detail_route="incidents:notification-detail",
    ),
    _spec(
        "list_overdue_incident_notifications",
        _("Notification obligations"),
        "bi-alarm",
        "list_overdue_incident_notifications(incident_id, regime, limit): every obligation whose deadline passed with nothing filed. The 'are we late' question.",
        ("incident_id", "regime", "recipient_kind", "authority_id", "limit", "offset"),
        title_fields=("reference",),
        subtitle_field="regime",
        summary_fields=("recipient", "authority_name", "due_at", "hours_overdue",
                        "incident_reference", "incident_title", "incident_manager"),
        detail_route="incidents:notification-detail",
    ),
    _spec(
        "list_personal_data_breachs",
        _("Personal data breaches"),
        "bi-person-lock",
        "list_personal_data_breachs(incident_id, high_risk_to_rights, workflow_state, limit): the GDPR Art. 33(5) record of an incident involving personal data.",
        ("incident_id", "controller_role", "article_34_exemption",
         "high_risk_to_rights", "special_categories", "cross_border_eu",
         "workflow_state", "search", "limit", "offset"),
        title_fields=("reference", "incident_title"),
        subtitle_field="workflow_state",
        summary_fields=("nature", "approximate_data_subjects", "approximate_records",
                        "high_risk_to_rights", "lead_authority_name",
                        "incident_reference"),
        detail_route="incidents:breach-detail",
    ),
    _spec(
        "list_post_incident_reviews",
        _("Post-incident reviews"),
        "bi-lightbulb",
        "list_post_incident_reviews(incident_id, effectiveness_verdict, workflow_state, limit): the lessons-learned record of an incident and its effectiveness verification.",
        ("incident_id", "root_cause_method", "recurrence_likelihood",
         "effectiveness_verdict", "workflow_state", "facilitator_id",
         "search", "limit", "offset"),
        title_fields=("reference", "incident_title"),
        subtitle_field="workflow_state",
        summary_fields=("root_cause", "scheduled_date", "effectiveness_review_date",
                        "is_effectiveness_overdue", "incident_reference"),
        detail_route="incidents:review-detail",
    ),
    _spec(
        "list_incident_evidences",
        _("Incident evidence"),
        "bi-shield-lock",
        "list_incident_evidences(incident_id, evidence_type, legal_hold, workflow_state, limit): the evidence register of an incident, with its seal and retention date.",
        ("incident_id", "evidence_type", "hash_algorithm", "tlp", "legal_hold",
         "workflow_state", "collected_by_id", "search", "limit", "offset"),
        title_fields=("reference", "title"),
        subtitle_field="workflow_state",
        summary_fields=("evidence_type", "collected_at", "collected_by_name",
                        "legal_hold", "retention_until", "last_integrity_check_ok",
                        "incident_reference"),
        detail_route="incidents:evidence-detail",
    ),
    _spec(
        "list_incident_response_actions",
        _("Response actions"),
        "bi-tools",
        "list_incident_response_actions(incident_id, action_type, status: planned|in_progress|done|blocked|cancelled, limit): what was actually done during a response.",
        ("incident_id", "action_type", "status", "owner_id", "performed_by_id",
         "effectiveness", "search", "limit", "offset"),
        title_fields=("reference", "title"),
        summary_fields=("action_type", "owner_name", "due_at", "completed_at",
                        "is_overdue", "incident_reference"),
        detail_route="incidents:incident-detail",
        url_pk_field="incident_id",
    ),
    # Documents (module 7)
    _spec(
        "list_policys",
        _("Documents"),
        "bi-file-earmark-text",
        "list_policys(search, document_type, workflow_state: draft|active|archived, owner_id, limit):"
        " policies, procedures and charters.",
        ("search", "document_type", "classification", "workflow_state", "owner_id",
         "parent_id", "limit", "offset"),
        title_fields=("reference", "title"),
        subtitle_field="workflow_state",
        summary_fields=("document_type", "next_review_date", "is_review_overdue",
                        "version_in_force"),
        detail_route="documents:policy-detail",
    ),
    _spec(
        "get_policy_in_force",
        _("Documents"),
        "bi-file-earmark-check",
        "get_policy_in_force(policy_id): the version of a document in force, its text and approval.",
        ("policy_id",),
        title_fields=("policy_reference", "policy_title"),
        subtitle_field="policy_state",
        summary_fields=("next_review_date", "is_review_overdue", "version_in_force"),
        detail_route="documents:policy-detail",
    ),
    _spec(
        "get_campaign_progress",
        _("Acknowledgement campaigns"),
        "bi-person-check",
        "get_campaign_progress(campaign_id): who acknowledged a document version, and the rate.",
        ("campaign_id",),
        title_fields=("reference", "name"),
        subtitle_field="workflow_state",
        summary_fields=("policy_title", "version_label", "due_date", "counts",
                        "completion_rate", "is_overdue"),
        detail_route="documents:acknowledgementcampaign-detail",
    ),
    # Training (module 9)
    _spec(
        "list_training_courses",
        _("Training courses"),
        "bi-mortarboard",
        "list_training_courses(search, course_type, workflow_state: draft|active|archived, limit): the training catalogue.",
        ("search", "course_type", "delivery", "workflow_state", "owner_id", "limit", "offset"),
        title_fields=("reference", "title"),
        subtitle_field="workflow_state",
        summary_fields=("course_type", "delivery", "validity_months"),
        detail_route="training:course-detail",
    ),
    _spec(
        "list_competencys",
        _("Competencies"),
        "bi-person-badge",
        "list_competencys(search, workflow_state, limit): what each role or group must know.",
        ("search", "workflow_state", "owner_id", "limit", "offset"),
        title_fields=("reference", "name"),
        subtitle_field="workflow_state",
        detail_route="training:competency-detail",
    ),
    _spec(
        "get_training_campaign_progress",
        _("Training campaigns"),
        "bi-person-check",
        "get_training_campaign_progress(campaign_id): who completed a training campaign, and the rate.",
        ("campaign_id",),
        title_fields=("reference", "name"),
        subtitle_field="workflow_state",
        summary_fields=("course_title", "due_date", "counts", "completion_rate", "is_overdue"),
        detail_route="training:campaign-detail",
    ),
    # Controls (module 8)
    _spec(
        "list_controls",
        _("Controls"),
        "bi-shield-check",
        "list_controls(search, workflow_state, effectiveness, requirement_id, risk_id, test_overdue, limit):"
        " security controls and their derived effectiveness.",
        ("search", "workflow_state", "theme", "nature", "automation", "owner_id", "effectiveness",
         "scope_id", "requirement_id", "risk_id", "support_asset_id", "policy_id", "objective_id",
         "framework_id", "test_overdue", "limit", "offset"),
        title_fields=("reference", "name"),
        subtitle_field="workflow_state",
        summary_fields=("theme", "effectiveness", "next_test_due", "is_test_overdue", "implemented_on"),
        detail_route="controls:control-detail",
    ),
    _spec(
        "get_control_effectiveness",
        _("Controls"),
        "bi-clipboard-check",
        "get_control_effectiveness(control_id): why a control is effective or not, test by test.",
        ("control_id",),
        title_fields=("reference", "name"),
        subtitle_field="effectiveness",
        summary_fields=("workflow_state", "effectiveness_updated_at", "next_test_due",
                        "is_effectiveness_stale", "active_tests"),
        detail_route="controls:control-detail",
    ),
    _spec(
        "get_requirement_coverage",
        _("Coverage"),
        "bi-grid-3x3-gap",
        "get_requirement_coverage(framework_id): the controls implementing each requirement (SoA view).",
        ("framework_id",),
        title_fields=("reference", "name"),
        subtitle_field="",
        summary_fields=("requirement_count", "totals", "rows"),
        detail_route="compliance:framework-detail",
    ),
    # Business continuity (module 10)
    _spec(
        "list_business_impact_analyses",
        _("Impact analyses"),
        "bi-clipboard-pulse",
        "list_business_impact_analyses(search, status, scope_id, owner_id, limit): business impact"
        " analyses, their entries count and review date.",
        ("search", "status", "scope_id", "owner_id", "limit", "offset"),
        title_fields=("reference", "name"),
        subtitle_field="status",
        summary_fields=("owner_name", "entry_count", "validated_at", "next_review_date", "is_review_overdue"),
        detail_route="continuity:analysis-detail",
    ),
    _spec(
        "list_continuity_plans",
        _("Continuity plans"),
        "bi-life-preserver",
        "list_continuity_plans(search, status, plan_type, activity_id, essential_asset_id, exercise_overdue,"
        " rto_not_met, limit): continuity plans, their recovery time and next exercise.",
        ("search", "status", "plan_type", "scope_id", "activity_id", "essential_asset_id", "exercise_overdue",
         "rto_not_met", "limit", "offset"),
        title_fields=("reference", "name"),
        subtitle_field="status",
        summary_fields=("plan_type", "owner_name", "recovery_minutes", "rto_not_met", "next_exercise_due",
                        "is_exercise_overdue"),
        detail_route="continuity:plan-detail",
    ),
    _spec(
        "list_continuity_exercises",
        _("Exercises"),
        "bi-stopwatch",
        "list_continuity_exercises(search, plan_id, status, outcome, scheduled_before, limit): exercises of"
        " the continuity plans and their outcome.",
        ("search", "plan_id", "status", "outcome", "scheduled_before", "limit", "offset"),
        title_fields=("reference", "name"),
        subtitle_field="status",
        summary_fields=("plan_reference", "exercise_type", "scheduled_on", "conducted_on", "outcome",
                        "objective_met"),
        detail_route="continuity:exercise-detail",
    ),
    _spec(
        "list_plan_activations",
        _("Activations"),
        "bi-exclamation-octagon",
        "list_plan_activations(plan_id, incident_id, status, limit): activations of the continuity plans.",
        ("plan_id", "incident_id", "status", "limit", "offset"),
        title_fields=("reference", "plan_name"),
        subtitle_field="status",
        summary_fields=("plan_reference", "incident_reference", "activated_at", "stood_down_at",
                        "achieved_recovery_minutes"),
        detail_route="continuity:activation-detail",
    ),
    _spec(
        "list_site_supplier_dependencys",
        _("Supplier dependencies"),
        "bi-diagram-2",
        "list_site_supplier_dependencys(site_id, supplier_id, criticality, limit): suppliers a"
        " site depends on. Find the site with list_sites (step 1), pass its id as site_id"
        " (step 2); 'supplier_name' is the supplier.",
        ("site_id", "supplier_id", "dependency_type", "criticality", "limit", "offset"),
        title_fields=("supplier_name",),
        subtitle_field="criticality",
        summary_fields=("supplier_name", "site_name", "dependency_type"),
        detail_route="assets:supplier-detail",
        url_pk_field="supplier_id",
    ),
]

TOOL_CATALOG = {spec.name: spec for spec in _SPECS}

# Tools that depend on the semantic index being built and enabled. They are
# only offered to the planner when AI_ASSISTANT_SEMANTIC_ENABLED is on, but
# stay in TOOL_CATALOG so the engine can still execute / re-validate them.
SEMANTIC_TOOL_NAMES = frozenset({"semantic_search_requirements"})


def active_specs():
    """Specs offered to the planner, honouring the semantic-search flag."""
    from django.conf import settings

    if settings.AI_ASSISTANT_SEMANTIC_ENABLED:
        return list(_SPECS)
    return [spec for spec in _SPECS if spec.name not in SEMANTIC_TOOL_NAMES]


def plan_schema(max_steps):
    """JSON Schema constraining the model's one-shot execution plan.

    The ``enum`` on the tool name makes any tool outside the active set
    impossible to decode; the engine still re-validates server-side.
    """
    return {
        "type": "object",
        "properties": {
            "steps": {
                "type": "array",
                "maxItems": max_steps,
                "items": {
                    "type": "object",
                    "properties": {
                        "tool": {
                            "type": "string",
                            "enum": sorted(spec.name for spec in active_specs()),
                        },
                        "arguments": {"type": "object"},
                    },
                    "required": ["tool"],
                },
            },
        },
        "required": ["steps"],
    }


def catalog_signatures():
    return "\n".join(spec.signature for spec in active_specs())
