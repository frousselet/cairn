<!-- GENERATED FILE - DO NOT EDIT BY HAND.
     Rendered from the MCP tool registry (`mcp/tools.py`) by `python manage.py generate_docs`.
     Change the code, then re-run the command. CI fails on a stale page. -->

# MCP tool parameters : Business continuity

Input schemas for the 45 `continuity` tools. The index of every module is in [mcp-tools.md](mcp-tools.md); a live server answers the same thing authoritatively through the `tools/list` JSON-RPC method.

## `activate_continuity_plan`

Activate an active continuity plan (RG-BCM-16) : opens the activation log and notifies the plan owner and the users of the steps' roles (RG-BCM-19). A plan has at most one active activation.

Requires `continuity.activation.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `plan_id` | `string` | yes | UUID of the active plan. |
| `reason` | `string` | yes | What happened, e.g. 'Main data centre flooded at 6 a.m.'. Opens the log. |
| `incident_id` | `string` | - | UUID of the incident that calls for the plan, when there is one. |

## `add_activation_log_entry`

Append a line to the log of an active activation (RG-BCM-17). Give step_id to mark a recovery step reached, once. The log is never edited.

Requires `continuity.activation.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `activation_id` | `string` | yes | UUID of the activation. |
| `text` | `string` | - | What happened. Optional when a step is given. |
| `step_id` | `string` | - | UUID of the recovery step reached, a step of the activated plan. |

## `add_bia_entry`

Add an entry to a draft business impact analysis : one activity or one essential asset (RG-BCM-01), its impact scores, MTD, RTO, RPO and dependencies. Requires continuity.bia.update : an entry is part of its analysis.

Requires `continuity.bia.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `analysis_id` | `string` | yes | UUID of the draft analysis the entry belongs to. Cannot change. |
| `activity_id` | `string` | - | UUID of the assessed activity (or give essential_asset_id, not both). Use list_activitys. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `essential_asset_id` | `string` | - | UUID of the assessed essential asset (or give activity_id, not both). Use list_essential_assets. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `impacts` | `object` | - | Scores 1 (negligible) to 4 (critical) per category (financial, operational, legal, reputational, safety), one per time window of the analysis, never decreasing (RG-BCM-02), e.g. {"financial": [1, 2, 3, 4, 4]}. |
| `mtd_hours` | `number` | - | Maximum tolerable downtime (MTD) in hours, e.g. 24. |
| `rto_hours` | `number` | - | Recovery time objective (RTO) in hours, never above the MTD (RG-BCM-03). |
| `rpo_hours` | `number` | - | Recovery point objective (RPO) in hours of data that may be lost. |
| `minimum_service_level` | `string` | - | What must still work during the disruption. |
| `peak_periods` | `string` | - | When a disruption hurts most, e.g. 'Month-end closing'. |
| `notes` | `string` | - | Anything the reviewer should know about the figures. |
| `support_asset_ids` | `array` | - | Support assets it depends on. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `supplier_ids` | `array` | - | Suppliers it cannot do without. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `site_ids` | `array` | - | Sites where it is carried out. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |

## `add_recovery_step`

Add a recovery step to a draft plan (RG-BCM-07, RG-BCM-08). Target times grow with the order. Requires continuity.plan.update.

Requires `continuity.plan.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `plan_id` | `string` | yes | UUID of the draft plan. Cannot change. |
| `title` | `string` | yes | What is done, e.g. 'Fail the ERP over to the secondary site'. |
| `description` | `string` | - | How it is done, or where the procedure is. |
| `owner_role_id` | `string` | yes | UUID of the role that carries out the step; its assigned users are notified on activation. Use list_roles. |
| `target_minutes` | `integer` | yes | Target time in minutes from the activation. |
| `order` | `integer` | - | Position in the plan. Defaults to the end. Prefer reorder_recovery_steps. |

## `business_impact_analysis_allowed_transitions`

List the lifecycle transitions the caller may perform on a business impact analysis from its current state.

Requires `continuity.bia.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `continuity_exercise_allowed_transitions`

List the lifecycle transitions the caller may perform on a continuity exercise from its current state.

Requires `continuity.exercise.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `continuity_plan_allowed_transitions`

List the lifecycle transitions the caller may perform on a continuity plan from its current state.

Requires `continuity.plan.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `create_business_impact_analysis`

Create a draft business impact analysis. Only the name is required; add its entries with add_bia_entry, then submit it with transition_business_impact_analysis(target_state='in_review'). Validating it (target_state='validated') writes the MTD, RTO and RPO of its essential assets (RG-BCM-05).

Requires `continuity.bia.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `name` | `string` | yes | Name, e.g. 'Impact analysis 2026 : operations'. |
| `description` | `string` | - | The method, who took part and the assumptions made. |
| `owner_id` | `string` | - | UUID of the person who runs the analysis and receives the review reminder. Use list_users. |
| `time_windows` | `array` | - | Durations the impacts are scored at, growing, e.g. ['4h', '24h', '72h', '1w', '1m'] (the default). Changed while the analysis is a draft and no entry has impacts. |
| `review_frequency_months` | `integer` | - | Months between two reviews, 1 to 36 (default 12), counted from the validation. |
| `scope_ids` | `array` | - | Scopes of the analysis (within your own). Validating it supersedes the analysis validated before it for the same scopes (RG-BCM-06). |

## `create_continuity_exercise`

Plan an exercise of an active plan. Record its results with update_continuity_exercise, then freeze them with transition_continuity_exercise(target_state='conducted'); validating it (target_state='validated') moves the next exercise date of the plan (RG-BCM-13).

Requires `continuity.exercise.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `plan_id` | `string` | yes | UUID of the active plan the exercise tests (RG-BCM-12). Cannot change. |
| `name` | `string` | yes | Name, e.g. 'Annual failover test'. |
| `exercise_type` | `string` | yes | Kind of exercise. |
| `scheduled_on` | `string` | yes | Planned date (ISO 8601 date). |
| `facilitator_id` | `string` | - | UUID of the person who runs the exercise. Use list_users. |
| `participant_ids` | `array` | - | UUIDs of the people who take part. |
| `scenario` | `string` | - | The disruption played, e.g. 'Ransomware on the file servers'. |
| `objectives` | `string` | - | What the exercise must show. |
| `conducted_on` | `string` | - | Date it was conducted (ISO 8601 date), never in the future. Frozen once results are recorded. |
| `achieved_recovery_minutes` | `integer` | - | Recovery time reached, in minutes. Compared with the smallest covered RTO (RG-BCM-14). |
| `outcome` | `string` | - | Result of the exercise. |
| `lessons_learned` | `string` | - | What to improve. Required for a partial or failed outcome. |

## `create_continuity_plan`

Create a draft continuity plan. The name and the type are required; add its steps with add_recovery_step, then submit it with transition_continuity_plan(target_state='in_review') and approve it (target_state='active'). An active plan is changed by revising it (target_state='draft', comment).

Requires `continuity.plan.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `name` | `string` | yes | Name, e.g. 'Data centre recovery'. |
| `plan_type` | `string` | yes | Kind of plan, required at creation. |
| `owner_id` | `string` | - | UUID of the person who answers for the plan and receives the exercise reminders. Use list_users. |
| `strategy` | `string` | - | How the activities come back : the alternative site, the workaround, the backup used. |
| `activation_criteria` | `string` | - | When the plan is activated, e.g. 'Data centre unavailable for more than one hour'. |
| `exercise_frequency_months` | `integer` | - | Months between two exercises, 1 to 36 (default 12). Editable on an active plan : it moves the next exercise date. |
| `document_id` | `string` | - | UUID of the approved plan document (documents module). Use list_policys. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `scope_ids` | `array` | - | Scopes of the plan (within your own). Its steps, exercises and activations inherit them. |
| `activity_ids` | `array` | - | Activities the plan covers. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `essential_asset_ids` | `array` | - | Essential assets the plan covers. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `support_asset_ids` | `array` | - | Support assets the plan covers. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `site_ids` | `array` | - | Sites the plan covers. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `requirement_ids` | `array` | - | Requirements the plan answers (ISO 22301, NIS2 21.2 c, DORA 11). Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |

## `delete_bia_entry`

Remove an entry while its analysis is a draft (RG-BCM-04).

Requires `continuity.bia.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `delete_business_impact_analysis`

Delete a draft business impact analysis and its entries. Past its draft it is archived instead.

Requires `continuity.bia.delete`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `delete_continuity_exercise`

Delete a planned exercise. Once conducted it is kept; a planned one can also be cancelled.

Requires `continuity.exercise.delete`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `delete_continuity_plan`

Delete a draft continuity plan and its steps. Past its draft it is retired instead.

Requires `continuity.plan.delete`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `delete_recovery_step`

Remove a recovery step while its plan is a draft (RG-BCM-08).

Requires `continuity.plan.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `get_activation_log`

Read the write-once log of an activation, oldest first (RG-BCM-17).

Requires `continuity.activation.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `activation_id` | `string` | yes | UUID of the activation. |

## `get_business_impact_analysis`

Get a business impact analysis with its figures and what it still needs before it is submitted ('completeness'). List its entries with list_bia_entries(analysis_id=...).

Requires `continuity.bia.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `get_business_impact_analysis_history`

Return the change history of a business impact analysis : field changes and lifecycle transitions with their comments.

Requires `continuity.bia.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the business impact analysis. |
| `limit` | `integer` | - | Max entries (default 100, max 500). |
| `offset` | `integer` | - | Entries to skip (pagination). |

## `get_continuity_exercise`

Get a continuity exercise with its results, whether the objective was met and the finding raised from it.

Requires `continuity.exercise.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `get_continuity_exercise_history`

Return the change history of a continuity exercise : field changes and lifecycle transitions with their comments.

Requires `continuity.exercise.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the continuity exercise. |
| `limit` | `integer` | - | Max entries (default 100, max 500). |
| `offset` | `integer` | - | Entries to skip (pagination). |

## `get_continuity_plan`

Get a continuity plan with its ordered recovery steps, its coverage, its feasibility and what it still needs before it is submitted ('completeness').

Requires `continuity.plan.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `get_continuity_plan_history`

Return the change history of a continuity plan : field changes and lifecycle transitions with their comments.

Requires `continuity.plan.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the continuity plan. |
| `limit` | `integer` | - | Max entries (default 100, max 500). |
| `offset` | `integer` | - | Entries to skip (pagination). |

## `get_plan_activation`

Get an activation of a continuity plan. Read its log with get_activation_log.

Requires `continuity.activation.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `get_plan_activation_history`

Return the change history of a plan activation : field changes and lifecycle transitions with their comments.

Requires `continuity.activation.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the plan activation. |
| `limit` | `integer` | - | Max entries (default 100, max 500). |
| `offset` | `integer` | - | Entries to skip (pagination). |

## `get_plan_feasibility`

Compare the recovery time of a plan (the latest step target, in minutes) with the smallest RTO of the targets it covers in the latest validated analysis (RG-BCM-10).

Requires `continuity.plan.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `plan_id` | `string` | yes | UUID of the plan. |

## `list_bia_entries`

List the entries of the business impact analyses : target, MTD, RTO, RPO, worst impact and suggested MTD.

Requires `continuity.bia.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `analysis_id` | `string` | - | Restrict to one analysis. |
| `activity_id` | `string` | - | Restrict to one activity. |
| `essential_asset_id` | `string` | - | Restrict to one essential asset. |
| `limit` | `integer` | - | Max items (default 25, max 100). |
| `offset` | `integer` | - | Items to skip (pagination). |

## `list_business_impact_analyses`

List the business impact analyses (BIA) : status, owner, number of entries, validation and review dates.

Requires `continuity.bia.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | `string` | - | Text searched in the reference, the name and the description. |
| `limit` | `integer` | - | Max items (default 25, max 100). |
| `offset` | `integer` | - | Items to skip (pagination). |
| `status` | `string` | - | Lifecycle state : draft, in_review, validated, archived (superseded). |
| `scope_id` | `string` | - | Restrict to one scope. |
| `owner_id` | `string` | - | Restrict to one owner. |

## `list_continuity_exercises`

List the continuity exercises : plan, type, dates, outcome and whether the objective was met.

Requires `continuity.exercise.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | `string` | - | Text searched in the reference, the name and the description. |
| `limit` | `integer` | - | Max items (default 25, max 100). |
| `offset` | `integer` | - | Items to skip (pagination). |
| `plan_id` | `string` | - | Restrict to one plan. |
| `status` | `string` | - | Lifecycle state : draft (planned), conducted, validated, archived. |
| `outcome` | `string` | - | Restrict to one outcome. |
| `scheduled_before` | `string` | - | Exercises scheduled on or before this date (ISO 8601 date). |

## `list_continuity_plans`

List the continuity plans : type, owner, recovery time, next exercise date, exercise overdue and RTO not met flags.

Requires `continuity.plan.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | `string` | - | Text searched in the reference, the name and the description. |
| `limit` | `integer` | - | Max items (default 25, max 100). |
| `offset` | `integer` | - | Items to skip (pagination). |
| `status` | `string` | - | Lifecycle state : draft, in_review, active, archived (retired). |
| `plan_type` | `string` | - | Restrict to one kind of plan. |
| `scope_id` | `string` | - | Restrict to one scope. |
| `activity_id` | `string` | - | Plans covering one activity. |
| `essential_asset_id` | `string` | - | Plans covering one essential asset. |
| `exercise_overdue` | `boolean` | - | true : active plans whose next exercise date has passed (RG-BCM-13). |
| `rto_not_met` | `boolean` | - | true : plans whose recovery time exceeds a covered RTO (RG-BCM-10). |

## `list_exercise_overdue_plans`

List the active plans whose next exercise date has passed (RG-BCM-13).

Requires `continuity.plan.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `limit` | `integer` | - | Max items (default 25, max 100). |
| `offset` | `integer` | - | Items to skip (pagination). |

## `list_plan_activations`

List the activations of the continuity plans : plan, incident, when, by whom, stand-down and achieved recovery time.

Requires `continuity.activation.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `plan_id` | `string` | - | Restrict to one plan. |
| `incident_id` | `string` | - | Restrict to one incident. |
| `status` | `string` | - | Lifecycle state : active, stood_down, archived. |
| `limit` | `integer` | - | Max items (default 25, max 100). |
| `offset` | `integer` | - | Items to skip (pagination). |

## `list_recovery_steps`

List the recovery steps of the plans, in order.

Requires `continuity.plan.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `plan_id` | `string` | - | Restrict to one plan. |
| `limit` | `integer` | - | Max items (default 25, max 100). |
| `offset` | `integer` | - | Items to skip (pagination). |

## `plan_activation_allowed_transitions`

List the lifecycle transitions the caller may perform on a plan activation from its current state.

Requires `continuity.activation.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `raise_finding_from_exercise`

Raise a finding from a validated exercise whose outcome is partial or fail (RG-BCM-15), its lessons learned as the description. Once per exercise. Requires continuity.exercise.approve.

Requires `continuity.exercise.approve`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `exercise_id` | `string` | yes | UUID of the exercise. |
| `finding_type` | `string` | yes | Kind of finding. |
| `recommendation` | `string` | - | Optional recommendation. |

## `reorder_recovery_steps`

Put the steps of a draft plan in a new order : give every step of the plan, once, first to last.

Requires `continuity.plan.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `plan_id` | `string` | yes | UUID of the plan. |
| `step_ids` | `array` | yes | UUIDs of all the steps of the plan, in the new order. |

## `stand_down_activation`

Stand an activation down (RG-BCM-18) : stamps who and when and the achieved recovery time (activation to the last step reached).

Requires `continuity.activation.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `activation_id` | `string` | yes | UUID of the active activation. |
| `comment` | `string` | yes | Why the activation ends, e.g. 'Services restored on the secondary site'. |

## `transition_business_impact_analysis`

Change the lifecycle state of a business impact analysis. The transition is checked against its lifecycle : required permission, mandatory comment and the gates of module 10 (what the record still needs).

Requires `continuity.bia.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the business impact analysis. |
| `target_state` | `string` | yes | Target state code (see business_impact_analysis_allowed_transitions). |
| `comment` | `string` | - | Comment, mandatory for the transitions that require one. |

## `transition_continuity_exercise`

Change the lifecycle state of a continuity exercise. The transition is checked against its lifecycle : required permission, mandatory comment and the gates of module 10 (what the record still needs).

Requires `continuity.exercise.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the continuity exercise. |
| `target_state` | `string` | yes | Target state code (see continuity_exercise_allowed_transitions). |
| `comment` | `string` | - | Comment, mandatory for the transitions that require one. |

## `transition_continuity_plan`

Change the lifecycle state of a continuity plan. The transition is checked against its lifecycle : required permission, mandatory comment and the gates of module 10 (what the record still needs).

Requires `continuity.plan.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the continuity plan. |
| `target_state` | `string` | yes | Target state code (see continuity_plan_allowed_transitions). |
| `comment` | `string` | - | Comment, mandatory for the transitions that require one. |

## `transition_plan_activation`

Change the lifecycle state of a plan activation. The transition is checked against its lifecycle : required permission, mandatory comment and the gates of module 10 (what the record still needs).

Requires `continuity.activation.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the plan activation. |
| `target_state` | `string` | yes | Target state code (see plan_activation_allowed_transitions). |
| `comment` | `string` | - | Comment, mandatory for the transitions that require one. |

## `update_bia_entry`

Update an entry while its analysis is a draft (RG-BCM-04).

Requires `continuity.bia.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the entry. |
| `analysis_id` | `string` | - | UUID of the draft analysis the entry belongs to. Cannot change. |
| `activity_id` | `string` | - | UUID of the assessed activity (or give essential_asset_id, not both). Use list_activitys. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `essential_asset_id` | `string` | - | UUID of the assessed essential asset (or give activity_id, not both). Use list_essential_assets. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `impacts` | `object` | - | Scores 1 (negligible) to 4 (critical) per category (financial, operational, legal, reputational, safety), one per time window of the analysis, never decreasing (RG-BCM-02), e.g. {"financial": [1, 2, 3, 4, 4]}. |
| `mtd_hours` | `number` | - | Maximum tolerable downtime (MTD) in hours, e.g. 24. |
| `rto_hours` | `number` | - | Recovery time objective (RTO) in hours, never above the MTD (RG-BCM-03). |
| `rpo_hours` | `number` | - | Recovery point objective (RPO) in hours of data that may be lost. |
| `minimum_service_level` | `string` | - | What must still work during the disruption. |
| `peak_periods` | `string` | - | When a disruption hurts most, e.g. 'Month-end closing'. |
| `notes` | `string` | - | Anything the reviewer should know about the figures. |
| `support_asset_ids` | `array` | - | Support assets it depends on. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `supplier_ids` | `array` | - | Suppliers it cannot do without. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `site_ids` | `array` | - | Sites where it is carried out. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |

## `update_business_impact_analysis`

Update a draft business impact analysis (RG-BCM-04). Past its draft it is refused : send it back with transition_business_impact_analysis first.

Requires `continuity.bia.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the analysis. |
| `name` | `string` | - | Name, e.g. 'Impact analysis 2026 : operations'. |
| `description` | `string` | - | The method, who took part and the assumptions made. |
| `owner_id` | `string` | - | UUID of the person who runs the analysis and receives the review reminder. Use list_users. |
| `time_windows` | `array` | - | Durations the impacts are scored at, growing, e.g. ['4h', '24h', '72h', '1w', '1m'] (the default). Changed while the analysis is a draft and no entry has impacts. |
| `review_frequency_months` | `integer` | - | Months between two reviews, 1 to 36 (default 12), counted from the validation. |
| `scope_ids` | `array` | - | Scopes of the analysis (within your own). Validating it supersedes the analysis validated before it for the same scopes (RG-BCM-06). |

## `update_continuity_exercise`

Update an exercise. Its results are frozen once recorded (RG-BCM-12).

Requires `continuity.exercise.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the exercise. |
| `plan_id` | `string` | - | UUID of the active plan the exercise tests (RG-BCM-12). Cannot change. |
| `name` | `string` | - | Name, e.g. 'Annual failover test'. |
| `exercise_type` | `string` | - | Kind of exercise. |
| `scheduled_on` | `string` | - | Planned date (ISO 8601 date). |
| `facilitator_id` | `string` | - | UUID of the person who runs the exercise. Use list_users. |
| `participant_ids` | `array` | - | UUIDs of the people who take part. |
| `scenario` | `string` | - | The disruption played, e.g. 'Ransomware on the file servers'. |
| `objectives` | `string` | - | What the exercise must show. |
| `conducted_on` | `string` | - | Date it was conducted (ISO 8601 date), never in the future. Frozen once results are recorded. |
| `achieved_recovery_minutes` | `integer` | - | Recovery time reached, in minutes. Compared with the smallest covered RTO (RG-BCM-14). |
| `outcome` | `string` | - | Result of the exercise. |
| `lessons_learned` | `string` | - | What to improve. Required for a partial or failed outcome. |

## `update_continuity_plan`

Update a draft continuity plan (RG-BCM-08). On an active plan only exercise_frequency_months is accepted : revise the plan first.

Requires `continuity.plan.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the plan. |
| `name` | `string` | - | Name, e.g. 'Data centre recovery'. |
| `plan_type` | `string` | - | Kind of plan, required at creation. |
| `owner_id` | `string` | - | UUID of the person who answers for the plan and receives the exercise reminders. Use list_users. |
| `strategy` | `string` | - | How the activities come back : the alternative site, the workaround, the backup used. |
| `activation_criteria` | `string` | - | When the plan is activated, e.g. 'Data centre unavailable for more than one hour'. |
| `exercise_frequency_months` | `integer` | - | Months between two exercises, 1 to 36 (default 12). Editable on an active plan : it moves the next exercise date. |
| `document_id` | `string` | - | UUID of the approved plan document (documents module). Use list_policys. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `scope_ids` | `array` | - | Scopes of the plan (within your own). Its steps, exercises and activations inherit them. |
| `activity_ids` | `array` | - | Activities the plan covers. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `essential_asset_ids` | `array` | - | Essential assets the plan covers. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `support_asset_ids` | `array` | - | Support assets the plan covers. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `site_ids` | `array` | - | Sites the plan covers. Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |
| `requirement_ids` | `array` | - | Requirements the plan answers (ISO 22301, NIS2 21.2 c, DORA 11). Only targets within your scopes and in a linkable lifecycle step are accepted (RG-BCM-20); the list replaces the current links. |

## `update_recovery_step`

Update a recovery step while its plan is a draft (RG-BCM-08).

Requires `continuity.plan.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the step. |
| `plan_id` | `string` | - | UUID of the draft plan. Cannot change. |
| `title` | `string` | - | What is done, e.g. 'Fail the ERP over to the secondary site'. |
| `description` | `string` | - | How it is done, or where the procedure is. |
| `owner_role_id` | `string` | - | UUID of the role that carries out the step; its assigned users are notified on activation. Use list_roles. |
| `target_minutes` | `integer` | - | Target time in minutes from the activation. |
| `order` | `integer` | - | Position in the plan. Defaults to the end. Prefer reorder_recovery_steps. |
