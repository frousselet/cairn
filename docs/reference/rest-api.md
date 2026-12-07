# REST API

Cairn exposes a full REST API under `/api/v1/`, built with Django REST Framework. Every domain resource supports CRUD, filtering, search, ordering, pagination and batch creation. All endpoints enforce the same RBAC permissions and scope-based tenancy as the web UI.

## Base paths

| Module | Base path |
| ------ | --------- |
| Accounts & auth | `/api/v1/` |
| Context | `/api/v1/context/` |
| Assets | `/api/v1/assets/` |
| Compliance | `/api/v1/compliance/` |
| Risks | `/api/v1/risks/` |
| Incidents | `/api/v1/incidents/` |
| Documents | `/api/v1/documents/` |
| Reports | `/api/v1/reports/` |
| Assistant | `/api/v1/assistant/` |
| Webhooks | `/api/v1/webhooks/` ([specification](../specs/governance/webhooks.md)) |
| MCP & OAuth | `/api/v1/mcp`, `/api/v1/oauth/` |

The complete route table is [generated from the URL resolver](generated/rest-endpoints.md). The detailed per-entity contracts (fields, validation, business rules) are documented in each module's specification: see [docs/specs/](../specs/README.md). To add an endpoint, see [sdk/rest-endpoint.md](../sdk/rest-endpoint.md).

## OpenAPI schema and viewer

The API describes itself in an OpenAPI 3 document generated from the code (drf-spectacular, `core/openapi.py`) : every route of `/api/v1/`, its parameters, its request body and its answers, envelope included.

| Address | What it serves |
| ------- | -------------- |
| `GET /api/v1/schema/` | The document in YAML; `?format=json` for JSON. A signed-in person only (session, JWT or OAuth token). |
| `GET /api/v1/docs/` | The document in Swagger UI, served from the instance's own static files (no outside origin, under the Content Security Policy). Linked from the About dialog. |
| MCP `describe_rest_api` | The list of operations (narrowed by path and method), or one operation in full with the component schemas it references. |

The schema is generated once per worker and language, and is the same for every person : what a request may do still depends on the permissions and scopes of the person it acts as. A generated client can rely on the names of the choice sets (`IncidentStatusEnum`...), taken from the class that declares them.

Three tests hold it to the API : it is generated without a warning and validates against the OpenAPI specification, it covers every route of `/api/v1/` (`core/tests/test_openapi.py`), and every read the demo dataset answers, lists, records and their actions, matches what it documents (the interface sweep, `core/tests/test_site_sweep.py`).

## Authentication

Three authentication methods are accepted:

| Method | Use case |
| ------ | -------- |
| Session | Browser-based access (web UI, same-origin AJAX) |
| JWT | API clients - obtain a token pair via `POST /api/v1/auth/login/`, refresh via `POST /api/v1/auth/refresh/` (token rotation enabled) |
| OAuth 2.0 bearer token | MCP and external integrations - see [mcp-server.md](mcp-server.md) |

Auth endpoints:

```
POST /api/v1/auth/login/     # email + password, returns JWT access/refresh pair
POST /api/v1/auth/refresh/   # rotate the refresh token
POST /api/v1/auth/logout/    # invalidate the session/token
GET  /api/v1/auth/me/        # current user profile (+ can_override_import_dates / can_create_users flags)
```

User provisioning:

```
POST /api/v1/users/invite/   # provision a user without a password (system.users.create)
```

Body: `{"email": "...", "last_name": "...", "first_name": "...", "groups": ["Contributeur"]}`. The account is created with an unusable password; the response returns `activation_url`, a single-use link the invitee opens to set their first credential. No password is ever accepted here.

## Conventions

- **Envelope**: a successful answer is `{"status": "success", "data": ...}`; a page of a list adds `"meta"` (`page`, `page_size`, `total_count`, `total_pages`). A record that has a `status` field of its own (an incident, a security event) is sent as it is, without the envelope.
- **Pagination**: page-number pagination, 25 items per page by default.
- **Filtering**: field filters via query parameters (django-filter), full-text search via `?search=`, ordering via `?ordering=field` / `?ordering=-field`.
- **Identifiers**: all domain objects use UUID primary keys.
- **Lifecycle**: state transitions go through dedicated transition endpoints/actions, never by patching a status field. Deletion is only allowed from a deletable lifecycle state.
- **Batch creation / upsert**: list resources accept batch creation (up to 500 objects, non-atomic with partial success reporting). Via the MCP layer, `batch_create_*` also accepts `match_on` for idempotent upsert (update on match instead of duplicating).
- **Audit**: every write is recorded in the object's history (django-simple-history) and increments its version.

## Incidents

The thirteen entities of module 6 are registered flat under `/api/v1/incidents/`. Nothing is nested under a parent path : a child is filtered by its parent (`?incident=<uuid>`) rather than addressed through it, so every row keeps one stable URL.

| Resource | Route |
| -------- | ----- |
| Incidents | `/api/v1/incidents/incidents/` |
| Security events | `/api/v1/incidents/security-events/` |
| Response plans | `/api/v1/incidents/response-plans/` |
| Response actions | `/api/v1/incidents/response-actions/` |
| Timeline entries | `/api/v1/incidents/timeline-entries/` |
| Evidence | `/api/v1/incidents/evidence/` |
| Custody events | `/api/v1/incidents/custody-events/` |
| Post-incident reviews | `/api/v1/incidents/post-incident-reviews/` |
| Reporting authorities | `/api/v1/incidents/reporting-authorities/` |
| Obligation templates | `/api/v1/incidents/obligation-templates/` |
| Notification obligations | `/api/v1/incidents/notifications/` |
| Notification filings | `/api/v1/incidents/notification-filings/` |
| Personal data breaches | `/api/v1/incidents/personal-data-breaches/` |

### Append-only entities

Three registers are ledgers, and the router publishes no verb that could rewrite one. `PUT`, `PATCH` and `DELETE` are not merely refused, they generate no route at all and answer `405`:

| Ledger | Verbs published | Correcting a mistake |
| ------ | --------------- | -------------------- |
| `timeline-entries/` | `GET`, `POST` | Append a further entry of type `correction` naming the entry it supersedes |
| `custody-events/` | `GET`, `POST` | Append a further handling act whose notes state what the earlier one got wrong |
| `notification-filings/` | `GET`, `POST`, `PATCH` | File again, superseding the earlier filing |

The one `PATCH` is the narrow completion of a filing : it accepts `outcome`, `acknowledged_at` and `external_reference` and nothing else, and any other key is rejected with a `400` rather than ignored. It runs through the model's own completion path, so a filing that has already been completed answers `409` instead of being overwritten.

`GET /api/v1/incidents/<ledger>/<uuid>/history/` is the tamper-detection surface on these three : a row whose trail shows more writes than the design allows was altered outside the supported paths.

### Conventions specific to the module

- **Permissions.** Six features gate the whole module : `incidents.incident`, `.event`, `.response_plan`, `.evidence`, `.notification` and `.review`. Child entities are gated by their parent's feature, so a timeline entry is `incidents.incident.*` and a custody event `incidents.evidence.*`. Appending to a ledger is an `update` on the parent, never a `create` : recording a handling act maintains the evidence item, and recording a filing discharges an obligation that already exists.
- **Tenancy.** Only the four scoped parents carry `scopes`. Every child and grandchild inherits the incident's perimeter through a declared scope path, enforced on this API, the generic workflow and history endpoints and the MCP layer alike. `reporting-authorities/` and `obligation-templates/` are shared catalogues and are deliberately not scope filtered.
- **Lifecycle.** Nine resources expose `POST .../<uuid>/transition/`; the four ledger and status-column entities (response actions, timeline entries, custody events, filings) run no lifecycle and publish no transition route. `workflow_state` is read-only everywhere : the transition endpoint is where the gates, the phase stamps and the immutable lifecycle event live. A governance refusal comes back as `403` (transition not permitted), `400` (a gate refused the move) or `409` (a write-once or append-only field was targeted), never as a `500`.
- **Derived clocks.** A notification obligation's `anchor_at`, `due_at`, `late_by` and overdue verdict are computed, never writable. `GET /api/v1/incidents/notifications/overdue/` answers "what is late" in one call, honouring every other filter, the search and the ordering; `?overdue=true` on the list route is the same definition, and the two cannot disagree.
- **Files.** Evidence artefacts and proof-of-filing documents appear in no payload. They are streamed by `GET .../evidence/<uuid>/download/`, `GET .../notifications/<uuid>/proof/` and `GET .../notification-filings/<uuid>/proof/`, each resolved through the scoped queryset and permission-checked, so an artefact carrying a TLP caveat is never one guessable media URL away. An item registered by reference, or one whose artefact is gone, is a `404`.
- **Bespoke actions.** `POST .../security-events/<uuid>/promote/` (`target`: `incident` or `vulnerability`, plus a mandatory `comment`) creates the target, declares it and moves the event on in one transaction, checking the create permission of the receiving register on top of the event's own transition permission. `POST .../evidence/<uuid>/verify-integrity/` re-measures the artefact, appends a custody row and returns one of three outcomes : `match`, `mismatch` or `not_verifiable`.

## Documents

The four entities of module 7 are registered flat under `/api/v1/documents/` : a version is filtered by its document (`?policy_id=<uuid>`) and an acknowledgement row by its campaign (`?campaign_id=<uuid>`). The contract is [docs/specs/m7-documents/](../specs/m7-documents/README.md).

| Resource | Route | Verbs |
| -------- | ----- | ----- |
| Documents (policies, procedures, charters...) | `/api/v1/documents/policies/` | CRUD, `transition/`, `history/`, `batch/`, `record-review/`, `new-version/` |
| Versions | `/api/v1/documents/policy-versions/` | CRUD, `transition/`, `history/`, `batch/` |
| Acknowledgement campaigns | `/api/v1/documents/acknowledgement-campaigns/` | CRUD, `transition/`, `history/`, `batch/`, `add-newcomers/` |
| Acknowledgements | `/api/v1/documents/acknowledgements/` | `GET` only, `mine/`, `acknowledge/`, `excuse/` |

- **Permissions.** Two features : `documents.policy` governs documents and their versions, `documents.acknowledgement` governs campaigns and the reading of their rows. `record-review/` needs `documents.policy.approve`, `new-version/` needs `documents.policy.update`, `add-newcomers/` and `excuse/` need `documents.acknowledgement.update`. Acknowledging needs no permission : `POST .../acknowledgements/<uuid>/acknowledge/` succeeds for the addressee only (channel `api`), and anyone else, an administrator included, gets a `400`.
- **Tenancy.** Documents and campaigns carry `scopes`; versions and acknowledgement rows inherit their document's. `acknowledgements/` lists the caller's own rows plus, with `documents.acknowledgement.read`, the rows of the campaigns in their scopes; `acknowledgements/mine/` lists the caller's own rows, pending first.
- **Frozen content.** From `in_review` onward a version's `content`, `version_label` and `change_summary` are frozen : a `PUT` / `PATCH` that changes one of them is answered `400` naming the field. A launched campaign likewise keeps its `policy_version`, `statement` and audience. A version never moves to another document.
- **Lifecycle.** `status` is the read-only `workflow_state`. Approving a version (`in_review -> in_force`) stamps `approved_by` / `approved_at`, supersedes the previous version in force and activates a draft document, in one transaction; a gate refusal (no content, no change summary on a later version, a campaign on a version not in force) comes back as `400` with its reason, a missing permission as `403`, a delete outside the draft step as `409`.
- **Files.** The PDF is uploaded through the web form only and its bytes appear in no payload : a version exposes `has_pdf`, `pdf_sha256` (to check a downloaded copy against the approved one) and `document_url`, the permission-checked download view.

## Assistant (Ask Cairn)

`POST /api/v1/assistant/ask/` answers a simple natural-language question using the optional AI assistant (pluggable LLM provider; see [docs/specs/assistant/](../specs/assistant/README.md)).

Request body: `{"q": "Quelles décisions ont été prises lors de la dernière revue de direction ?", "language": "fr"}` (`language` optional, defaults to the request language).

Response `200`: `{"summary": "...", "language": "fr", "degraded": false, "refused_tools": [], "results": [{"tool": "list_management_review_decisions", "label": "Decisions", "error": null, "records": [{"title": "DECS-1 ...", "subtitle": "pending", "url": "/reports/decisions/<uuid>/", "icon": "bi-check2-square"}]}]}`. Records are real database objects the caller is allowed to read; the summary sentence is AI-generated and must be verified against them.

Errors: `400` on invalid `q`; `503` with a stable code (`assistant_disabled`, `assistant_unreachable`, `model_missing`, `model_error`) when the assistant is disabled or its configured LLM provider is unavailable.
