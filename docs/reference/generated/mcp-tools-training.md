<!-- GENERATED FILE - DO NOT EDIT BY HAND.
     Rendered from the MCP tool registry (`mcp/tools.py`) by `python manage.py generate_docs`.
     Change the code, then re-run the command. CI fails on a stale page. -->

# MCP tool parameters : Training and awareness

Input schemas for the 33 `training` tools. The index of every module is in [mcp-tools.md](mcp-tools.md); a live server answers the same thing authoritatively through the `tools/list` JSON-RPC method.

## `add_training_campaign_newcomers`

Re-resolve the audience of a running training campaign (RG-TRN-05): creates an enrolment, and sends the request, for every user, group member or role assignee who has none yet. Existing enrolments are never touched. Recorded in the campaign history.

Requires `training.campaign.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `campaign_id` | `string` | yes | UUID of the running campaign. Use list_training_campaigns. |

## `batch_create_competencys`

Create or upsert multiple competencys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts.

Requires `training.competency.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `items` | `array` | yes | Array of competency objects to create or upsert (max 500). |
| `match_on` | `array` | - | Optional business key: list of writable field names used to find an existing record (e.g. ["name"]). When an item matches, it is updated; otherwise it is created. Omit for create-only behaviour. Many-to-many fields are not allowed. |

## `batch_create_training_campaigns`

Create or upsert multiple training campaigns in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts.

Requires `training.campaign.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `items` | `array` | yes | Array of training campaign objects to create or upsert (max 500). |
| `match_on` | `array` | - | Optional business key: list of writable field names used to find an existing record (e.g. ["name"]). When an item matches, it is updated; otherwise it is created. Omit for create-only behaviour. Many-to-many fields are not allowed. |

## `batch_create_training_courses`

Create or upsert multiple training courses in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts.

Requires `training.course.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `items` | `array` | yes | Array of training course objects to create or upsert (max 500). |
| `match_on` | `array` | - | Optional business key: list of writable field names used to find an existing record (e.g. ["name"]). When an item matches, it is updated; otherwise it is created. Omit for create-only behaviour. Many-to-many fields are not allowed. |

## `competency_allowed_transitions`

List the lifecycle transitions the caller may perform on a competency from its current state.

Requires `training.competency.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `create_competency`

Create a new competency

Requires `training.competency.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `name` | `string` | yes | Competency name, e.g. 'Security awareness' or 'Secure development'. |
| `description` | `string` | - | What holding the competency means. |
| `owner_id` | `string` | - | UUID of the person responsible for the competency, told when it expires for someone. Use list_users. |
| `scope_ids` | `array` | - | Scopes of the competency. |
| `required_for_role_ids` | `array` | - | Roles whose assigned users must hold it. Use list_roles. |
| `required_for_group_ids` | `array` | - | Groups whose active members must hold it. Use list_groups. |
| `satisfied_by_ids` | `array` | - | Courses whose completion grants it (any one of them). Use list_training_courses. |
| `created_at` | `string` | - | Optional ISO 8601 date-time to preserve from a legacy system on bulk import (e.g. 2023-05-12T09:00:00Z). Requires the 'system.data_import.override_dates' permission; ignored without it. |
| `updated_at` | `string` | - | Optional ISO 8601 date-time to preserve from a legacy system on bulk import (e.g. 2023-05-12T09:00:00Z). Requires the 'system.data_import.override_dates' permission; ignored without it. |

## `create_training_campaign`

Create a draft training campaign asking an audience (users, groups, roles) to complete one course by a due date. Nothing is sent until the campaign is launched with transition_training_campaign(target_state='running'), which requires an active course, an audience and a due date not yet past, and resolves the audience once into one enrolment per active person; get_training_campaign lists what is still missing ('completeness').

Requires `training.campaign.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `name` | `string` | yes | Campaign name, e.g. 'Security awareness 2027 : all staff'. |
| `course_id` | `string` | yes | UUID of the course delivered. It must be active when the campaign is launched. Use list_training_courses. |
| `message` | `string` | - | Message sent to each addressee with the request. |
| `due_date` | `string` | yes | Completion deadline (ISO 8601 date). Drives reminders and the calendar. |
| `session_date` | `string` | - | Start of a classroom or webinar session (ISO 8601 date-time), shown in the calendar. |
| `session_end` | `string` | - | End of the session (ISO 8601 date-time), never before its start. |
| `location` | `string` | - | Room, address or meeting link of the session. |
| `trainer_id` | `string` | - | UUID of the person delivering the session and recording completions. Use list_users. |
| `scope_ids` | `array` | - | Scopes of the campaign. Defaults to the course's scopes when omitted. |
| `audience_user_ids` | `array` | - | Named addressees (user UUIDs). Use list_users. |
| `audience_group_ids` | `array` | - | Groups whose active members are enrolled at launch. Use list_groups. |
| `audience_role_ids` | `array` | - | Roles whose assigned users are enrolled at launch. Use list_roles. |

## `create_training_course`

Create a new training course

Requires `training.course.create`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `title` | `string` | yes | Course title, e.g. 'Annual security awareness'. |
| `description` | `string` | - | What the course covers and who it is for. |
| `course_type` | `string` | - | Kind of course (default 'awareness'). |
| `delivery` | `string` | - | How the course is delivered (default 'elearning'). |
| `duration_minutes` | `integer` | - | Expected duration in minutes. |
| `provider` | `string` | - | Who delivers it (an internal team or a training company). |
| `provider_supplier_id` | `string` | - | UUID of the supplier delivering it, when it is a registered supplier. Use list_suppliers. |
| `validity_months` | `integer` | - | Months a completion stays valid (1 to 120). Empty : it never expires. |
| `pass_mark` | `integer` | - | Minimum score, 0 to 100, for a recorded score to count as completed. Empty : any completion passes. |
| `allows_self_attestation` | `boolean` | - | Whether the addressee may declare the course completed themselves (reading, short e-learning). |
| `attestation_statement` | `string` | - | Sentence the addressee confirms when self-attesting; {title} is replaced by the course title. |
| `owner_id` | `string` | - | UUID of the person responsible for the course. Use list_users. |
| `scope_ids` | `array` | - | Scopes of the course. Its campaigns take them by default. |
| `requirement_ids` | `array` | - | Requirements the course helps meet (ISO 27001 A.6.3, NIS2 art. 20). Use list_requirements. |
| `policy_ids` | `array` | - | Documents the course teaches. Use list_policys. |
| `created_at` | `string` | - | Optional ISO 8601 date-time to preserve from a legacy system on bulk import (e.g. 2023-05-12T09:00:00Z). Requires the 'system.data_import.override_dates' permission; ignored without it. |
| `updated_at` | `string` | - | Optional ISO 8601 date-time to preserve from a legacy system on bulk import (e.g. 2023-05-12T09:00:00Z). Requires the 'system.data_import.override_dates' permission; ignored without it. |

## `delete_competency`

Delete a competency

Requires `training.competency.delete`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `delete_training_campaign`

Delete a training campaign

Requires `training.campaign.delete`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `delete_training_course`

Delete a training course

Requires `training.course.delete`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `excuse_enrolment`

Excuse a pending training enrolment (a leaver, a long absence) with a mandatory reason (RG-TRN-07). The enrolment leaves the completion rate's denominator and keeps its history; it can never be changed again.

Requires `training.campaign.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `enrolment_id` | `string` | yes | UUID of the pending enrolment. Use list_training_enrolments. |
| `reason` | `string` | yes | Why this person is excused (mandatory). |

## `get_competency`

Get a competency by ID

Requires `training.competency.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `get_competency_history`

Return the change history of a competency: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline.

Requires `training.competency.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the competency |
| `limit` | `integer` | - | Max entries (default 100, max 500). |
| `offset` | `integer` | - | Entries to skip (pagination). |

## `get_competency_matrix`

Read the competency matrix (RG-TRN-14, RG-TRN-15): for every active person required to hold an active competency (through their roles or groups), one cell per required competency with its status (up_to_date, expiring within 60 days, expired, missing), the latest valid completion and its end of validity. Only completed enrolments count: a later fail does not remove a valid competency.

Requires `training.competency.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `scope_id` | `string` | - | Restrict to the competencies of one scope. Use list_scopes. |
| `role_id` | `string` | - | Restrict to the people assigned to one role. Use list_roles. |
| `user_id` | `string` | - | Restrict to one person. |
| `status` | `string` | - | Keep only the cells in this status (and the people who have one). |

## `get_training_campaign`

Get a training campaign by ID

Requires `training.campaign.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `get_training_campaign_history`

Return the change history of a training campaign: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline.

Requires `training.campaign.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the training campaign |
| `limit` | `integer` | - | Max entries (default 100, max 500). |
| `offset` | `integer` | - | Entries to skip (pagination). |

## `get_training_campaign_progress`

Read the progress of a training campaign: enrolments by status (pending, completed, failed, excused, expired, total) and the completion rate, an integer percentage computed as completed / (all enrolments - excused ones) (RG-TRN-11), frozen once the campaign closes.

Requires `training.campaign.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `campaign_id` | `string` | yes | UUID of the campaign. Use list_training_campaigns. |

## `get_training_course`

Get a training course by ID

Requires `training.course.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `get_training_course_history`

Return the change history of a training course: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline.

Requires `training.course.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the training course |
| `limit` | `integer` | - | Max entries (default 100, max 500). |
| `offset` | `integer` | - | Entries to skip (pagination). |

## `import_training_completions`

Import completions into a running training campaign from a CSV given as text (RG-TRN-12, RG-TRN-13), for an export of a learning platform or a phishing simulation tool. Columns: email, completed_on (YYYY-MM-DD), optional score (0 to 100) and result (pass / fail). dry_run defaults to true and changes nothing: it reports what each line would do (complete, fail, already_done, unknown_person, not_in_audience, invalid). Call it again with dry_run=false, on the user's confirmation, to apply: only pending enrolments of people in the audience change, each keeping the file name and its SHA-256.

Requires `training.campaign.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `campaign_id` | `string` | yes | UUID of the running campaign. Use list_training_campaigns. |
| `csv_text` | `string` | yes | The CSV content (comma, semicolon or tab separated, at most 2 MB and 10,000 lines). |
| `dry_run` | `boolean` | - | Report without changing anything (default true). |
| `file_name` | `string` | - | Name of the source file, kept on each imported enrolment (default 'import.csv'). |

## `list_competencys`

List competencys with optional search and filters

Requires `training.competency.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | `string` | - | Text search query |
| `limit` | `integer` | - | Max items to return (default 25, max 100) |
| `offset` | `integer` | - | Offset for pagination |
| `workflow_state` | `string` | - | Filter by workflow_state |
| `owner_id` | `string` | - | Filter by owner_id |

## `list_training_campaigns`

List training campaigns with optional search and filters

Requires `training.campaign.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | `string` | - | Text search query |
| `limit` | `integer` | - | Max items to return (default 25, max 100) |
| `offset` | `integer` | - | Offset for pagination |
| `workflow_state` | `string` | - | Filter by workflow_state |
| `course_id` | `string` | - | Filter by course_id |
| `trainer_id` | `string` | - | Filter by trainer_id |

## `list_training_courses`

List training courses with optional search and filters

Requires `training.course.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | `string` | - | Text search query |
| `limit` | `integer` | - | Max items to return (default 25, max 100) |
| `offset` | `integer` | - | Offset for pagination |
| `course_type` | `string` | - | Filter by course_type |
| `delivery` | `string` | - | Filter by delivery |
| `workflow_state` | `string` | - | Filter by workflow_state |
| `owner_id` | `string` | - | Filter by owner_id |

## `record_training_completion`

Record that a person completed a training (RG-TRN-08 to RG-TRN-10), as the trainer or the training manager: the date, an optional score, the 'mcp' channel and the caller as recorder, on a write-once enrolment. A score below the course's pass mark records a fail. The campaign must be running and the enrolment pending; the date can be at most 90 days before the launch and never in the future.

Requires `training.campaign.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `enrolment_id` | `string` | yes | UUID of the pending enrolment. Use list_training_enrolments. |
| `completed_on` | `string` | yes | Completion date (ISO 8601 date). |
| `score` | `integer` | - | Score obtained, 0 to 100 (optional). |

## `training_campaign_allowed_transitions`

List the lifecycle transitions the caller may perform on a training campaign from its current state.

Requires `training.campaign.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `training_course_allowed_transitions`

List the lifecycle transitions the caller may perform on a training course from its current state.

Requires `training.course.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object |

## `transition_competency`

Change the lifecycle state of a competency (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping).

Requires `training.competency.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the competency |
| `target_state` | `string` | yes | Target lifecycle state code (see <entity>_allowed_transitions). |
| `comment` | `string` | - | Comment, mandatory for transitions that require one. |

## `transition_training_campaign`

Change the lifecycle state of a training campaign (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping).

Requires `training.campaign.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the training campaign |
| `target_state` | `string` | yes | Target lifecycle state code (see <entity>_allowed_transitions). |
| `comment` | `string` | - | Comment, mandatory for transitions that require one. |

## `transition_training_course`

Change the lifecycle state of a training course (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping).

Requires `training.course.read`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the training course |
| `target_state` | `string` | yes | Target lifecycle state code (see <entity>_allowed_transitions). |
| `comment` | `string` | - | Comment, mandatory for transitions that require one. |

## `update_competency`

Update an existing competency

Requires `training.competency.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object to update |
| `name` | `string` | - | Competency name, e.g. 'Security awareness' or 'Secure development'. |
| `description` | `string` | - | What holding the competency means. |
| `owner_id` | `string` | - | UUID of the person responsible for the competency, told when it expires for someone. Use list_users. |
| `scope_ids` | `array` | - | Scopes of the competency. |
| `required_for_role_ids` | `array` | - | Roles whose assigned users must hold it. Use list_roles. |
| `required_for_group_ids` | `array` | - | Groups whose active members must hold it. Use list_groups. |
| `satisfied_by_ids` | `array` | - | Courses whose completion grants it (any one of them). Use list_training_courses. |

## `update_training_campaign`

Update a training campaign. Everything is editable in draft; once launched, the course and the audience are fixed (RG-TRN-05) and only the name, message, due date, session details, trainer and scopes may change.

Requires `training.campaign.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the campaign to update. |
| `name` | `string` | - | Campaign name, e.g. 'Security awareness 2027 : all staff'. |
| `course_id` | `string` | - | UUID of the course delivered. It must be active when the campaign is launched. Use list_training_courses. |
| `message` | `string` | - | Message sent to each addressee with the request. |
| `due_date` | `string` | - | Completion deadline (ISO 8601 date). Drives reminders and the calendar. |
| `session_date` | `string` | - | Start of a classroom or webinar session (ISO 8601 date-time), shown in the calendar. |
| `session_end` | `string` | - | End of the session (ISO 8601 date-time), never before its start. |
| `location` | `string` | - | Room, address or meeting link of the session. |
| `trainer_id` | `string` | - | UUID of the person delivering the session and recording completions. Use list_users. |
| `scope_ids` | `array` | - | Scopes of the campaign. Defaults to the course's scopes when omitted. |
| `audience_user_ids` | `array` | - | Named addressees (user UUIDs). Use list_users. |
| `audience_group_ids` | `array` | - | Groups whose active members are enrolled at launch. Use list_groups. |
| `audience_role_ids` | `array` | - | Roles whose assigned users are enrolled at launch. Use list_roles. |

## `update_training_course`

Update an existing training course

Requires `training.course.update`.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | yes | UUID of the object to update |
| `title` | `string` | - | Course title, e.g. 'Annual security awareness'. |
| `description` | `string` | - | What the course covers and who it is for. |
| `course_type` | `string` | - | Kind of course (default 'awareness'). |
| `delivery` | `string` | - | How the course is delivered (default 'elearning'). |
| `duration_minutes` | `integer` | - | Expected duration in minutes. |
| `provider` | `string` | - | Who delivers it (an internal team or a training company). |
| `provider_supplier_id` | `string` | - | UUID of the supplier delivering it, when it is a registered supplier. Use list_suppliers. |
| `validity_months` | `integer` | - | Months a completion stays valid (1 to 120). Empty : it never expires. |
| `pass_mark` | `integer` | - | Minimum score, 0 to 100, for a recorded score to count as completed. Empty : any completion passes. |
| `allows_self_attestation` | `boolean` | - | Whether the addressee may declare the course completed themselves (reading, short e-learning). |
| `attestation_statement` | `string` | - | Sentence the addressee confirms when self-attesting; {title} is replaced by the course title. |
| `owner_id` | `string` | - | UUID of the person responsible for the course. Use list_users. |
| `scope_ids` | `array` | - | Scopes of the course. Its campaigns take them by default. |
| `requirement_ids` | `array` | - | Requirements the course helps meet (ISO 27001 A.6.3, NIS2 art. 20). Use list_requirements. |
| `policy_ids` | `array` | - | Documents the course teaches. Use list_policys. |
