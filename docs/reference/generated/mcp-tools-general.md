<!-- GENERATED FILE - DO NOT EDIT BY HAND.
     Rendered from the MCP tool registry (`mcp/tools.py`) by `python manage.py generate_docs`.
     Change the code, then re-run the command. CI fails on a stale page. -->

# MCP tool parameters : General

Input schemas for the 25 `general` tools. The index of every module is in [mcp-tools.md](mcp-tools.md); a live server answers the same thing authoritatively through the `tools/list` JSON-RPC method.

## `acknowledge_policy_version`

Acknowledge, as the authenticated user, a document version one has been asked to read (RG-DOC-16 / RG-DOC-17). Records the time, the confirmed statement and the 'mcp' channel on a write-once row. Only the addressee can acknowledge their own row: nobody, an administrator included, can acknowledge on someone else's behalf. Only act on the user's explicit confirmation that they have read the document.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `acknowledgement_id` | `string` | yes | UUID of the caller's own pending row, from list_my_pending_acknowledgements. |

## `ask_assistant`

Ask Cairn's natural-language assistant a read-only question about GRC data (e.g. 'Which decisions were made at the last management review?'). Requires the optional AI assistant to be enabled (AI_ASSISTANT_ENABLED). The answer cites real records; data access enforces the caller's permissions.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `question` | `string` | yes | Natural-language question |
| `language` | `string` | - | ISO language code for the answer (default en) |

## `check_for_updates`

Report whether a newer Cairn release is published than the one this instance runs. Returns 'state' ('outdated', 'current', 'unknown' when GitHub cannot be reached or the build carries no release number, 'disabled' when the check is switched off), the running version, the latest published version and the URL of its release notes.

No parameters.

## `create_saved_filter`

Save a named list filter for the current user. `query` is the list's filter query string; `view_key` is the list key (e.g. context.issue).

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `view_key` | `string` | yes | List key, e.g. context.issue |
| `name` | `string` | yes | Filter name |
| `query` | `string` | - | Filter query string |
| `is_shared` | `boolean` | - | Share with everyone (default false) |

## `delete_saved_filter`

Delete one of the current user's saved list filters by id.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `describe_rest_api`

Describe the REST API of this instance (/api/v1/) from its OpenAPI 3 schema, the one served at /api/v1/schema/ and shown at /api/v1/docs/. Without operation_id : the list of operations (operation_id, method, path, tags, summary), narrowed by path_prefix and method, with 'count' and 'truncated'. With operation_id : that operation in full (parameters, request body, answers) and every component schema it references. A successful answer of the API is wrapped as {"status": "success", "data": ...}; a list is paginated and adds "meta". Every request acts as the person signed in, with their permissions and scopes.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `path_prefix` | `string` | - | Only the paths starting with this prefix, e.g. '/api/v1/risks/'. |
| `method` | `string` | - | Only the operations of this HTTP method. |
| `operation_id` | `string` | - | The operation to describe in full, as the list names it (e.g. 'context_scopes_list'). |
| `limit` | `integer` | - | Most operations listed (default 200, at most 1000). |

## `get_accessibility_statement`

Read what Cairn states about its own accessibility, as the About dialog shows it : 'standard', 'version' and 'level' (the level the product is built to meet), 'conformance' ('not_assessed' until a person has evaluated the product against every criterion; otherwise 'fully_conformant', 'partially_conformant' or 'non_conformant'), 'target' and 'limits' (the two sentences of the statement), 'checks' (the automated checks run on every change, each with the file of the repository that runs it) and 'report_url' (where to report a barrier). Automated checks never prove conformance : do not report the product as conformant unless 'conformance' says so.

No parameters.

## `get_dashboard_layout`

Get the currently authenticated user's home-dashboard widget layout (ordered list of {key, id, size, visible, zone, params}) and the catalogue of available widgets with their allowed sizes. `id` is the widget type and `key` is the per-instance id. A size is a 'WxH' tile token: width W in 1..4 quarter-columns (1=1/4 .. 4=full width) by height H in 1..4 fixed row units, e.g. '2x1' or '4x2'. A widget with `multiple: true` (e.g. 'indicator') can appear several times, each instance carrying its own `params` (the indicator widget takes `{indicator: <id>, show_chart: bool}`).

No parameters.

## `get_glossary`

The vocabulary of the application : each notion under the one name the interface gives it (essential asset, stakeholder, control...), a plain definition, the other names people know it by, and the acronyms spelled out (ISMS, RTO, SPOF...). Use it to speak the words the user sees on screen, and to map a word they use (asset, audit, CIA) to the name the product uses. No permission required : it holds no record.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `query` | `string` | - | Optional word to look up, by any name a notion is known by, or within a definition. |
| `language` | `string` | - | Language of the answer. Defaults to the language of the user. |

## `get_me`

Get information about the currently authenticated user, including capability flags: 'can_override_import_dates' (may set created_at / updated_at on import) and 'can_create_users'.

No parameters.

## `get_module_completeness`

Get how complete each module is for the authenticated user, least complete first (the dashboard's Completeness by module widget). Each entry is {key, label, icon, complete, total, percent, blocking, actions}: `complete` records out of `total` records the user may reach in the module's registers (archived ones left out), `percent` the rounded share, `blocking` the records a blocking requirement holds back, and `actions` the first blocking requirements as {record, url, action}. A module with no record to complete is left out.

No parameters.

## `help`

Get usage documentation for the Cairn MCP server. Call without arguments for the full guide, or with a topic for focused help. Topics: context, assets, compliance, risks, incidents, documents, training, controls, continuity, batch, workflow, permissions, examples, users

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `topic` | `string` | - | Optional topic: context, assets, compliance, risks, incidents, documents, training, controls, continuity, batch, workflow, permissions, examples, users |

## `kanban_board`

Get the unified To do / Doing / Done board aggregating action plans, treatment actions, audits and risk assessments (read-only)

No parameters.

## `list_dependencies`

List the third-party open source components this Cairn instance is built on : name, owner (the organisation publishing it), resolved version, official repository URL and what each one is used for. Same registry as the About modal. Optionally filtered by group.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `group` | `string` | - | Restrict to one group: 'backend' (Python), 'frontend' (JavaScript, CSS, fonts) or 'development' (test and lint tooling). |

## `list_my_pending_acknowledgements`

List the documents the authenticated user has been asked to acknowledge and has not yet, soonest deadline first: the campaign, the document and version, the due date, and the exact statement to confirm. Needs no permission: every user sees their own requests. Read the text with get_policy_version(policy_version_id) before acknowledging.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `limit` | `integer` | - | Max items to return (default 25, max 100) |
| `offset` | `integer` | - | Offset for pagination |

## `list_my_trainings`

List the trainings of the authenticated user: the enrolments still to complete (soonest deadline first, with the statement to confirm when the course allows self-attestation), the competencies their roles and groups require with their status and validity, and their last 50 completed, failed, excused or expired enrolments. Needs no permission: every user sees their own.

No parameters.

## `list_notifications`

List the currently authenticated user's in-app notifications (most recent first), with the unread count. Set unread_only=true to only return unread notifications.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `unread_only` | `boolean` | - | Only unread notifications. |
| `limit` | `integer` | - | Max results (default 20, max 100). |

## `list_policy_acknowledgements`

List acknowledgement rows (one per addressee and campaign): the caller's own rows, plus the rows of the campaigns within their scopes when they hold documents.acknowledgement.read. Rows are write-once evidence and have no update or delete tool.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `campaign_id` | `string` | - | Restrict to one campaign. |
| `policy_id` | `string` | - | Restrict to the campaigns of one document. |
| `user_id` | `string` | - | Restrict to one addressee. |
| `status` | `string` | - | Restrict to one row status. |
| `limit` | `integer` | - | Max items to return (default 25, max 100) |
| `offset` | `integer` | - | Offset for pagination |

## `list_saved_filters`

List the current user's saved list filters (own + shared). Optional view_key (e.g. 'context.issue') narrows to one list.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | `string` | - | Text search query |
| `limit` | `integer` | - | Max items to return (default 25, max 100) |
| `offset` | `integer` | - | Offset for pagination |
| `view_key` | `string` | - | List key, e.g. context.issue |

## `list_training_enrolments`

List training enrolments (one per person and campaign): the caller's own, plus those of the campaigns within their scopes when they hold training.campaign.read. Enrolments are evidence and have no create, update or delete tool: record_training_completion, self_attest_training, excuse_enrolment and import_training_completions are their only write paths.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `campaign_id` | `string` | - | Restrict to one campaign. |
| `course_id` | `string` | - | Restrict to the campaigns of one course. |
| `user_id` | `string` | - | Restrict to one person. |
| `status` | `string` | - | Restrict to one status. |
| `limit` | `integer` | - | Max items to return (default 25, max 100) |
| `offset` | `integer` | - | Offset for pagination |

## `mark_all_notifications_read`

Mark all of the authenticated user's unread notifications as read.

No parameters.

## `mark_notification_read`

Mark one of the authenticated user's notifications as read.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the notification |

## `self_attest_training`

Declare, as the authenticated user, that one has completed a training one is enrolled in (RG-TRN-08), when its course allows self-attestation. Records today's date, the confirmed statement and the 'self' channel on a write-once enrolment. Only the addressee can self-attest. Only act on the user's explicit confirmation that they completed it.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `enrolment_id` | `string` | yes | UUID of the caller's own pending enrolment, from list_my_trainings. |

## `update_dashboard_layout`

Replace the currently authenticated user's home-dashboard widget layout. Pass `layout` as an ordered list of {key, id, size, visible, zone, params} instances; use get_dashboard_layout first to discover widget ids, allowed sizes and which widgets are 'multiple'. Give each instance of a 'multiple' widget a distinct key. The payload is sanitised against the registry.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `layout` | `array` | yes | Ordered widget instances {key, id, size, visible, zone, params}. |

## `update_me`

Update the currently authenticated user's profile (self-service). Accepts first_name, last_name, phone, language, timezone, theme_preference.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `first_name` | `string` | - | First name. |
| `last_name` | `string` | - | Last name. |
| `phone` | `string` | - | Phone number. |
| `language` | `string` | - | Interface language code (empty for auto, 'fr', 'en'). |
| `timezone` | `string` | - | IANA timezone, e.g. 'Europe/Paris'. |
| `theme_preference` | `string` | - | Display theme. 'system' follows the OS preference. |
