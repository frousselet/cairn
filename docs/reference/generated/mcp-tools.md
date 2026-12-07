<!-- GENERATED FILE - DO NOT EDIT BY HAND.
     Rendered from the MCP tool registry (`mcp/tools.py`) by `python manage.py generate_docs`.
     Change the code, then re-run the command. CI fails on a stale page. -->

# MCP tools

Cairn's MCP server exposes the whole platform to AI assistants and scripts over JSON-RPC 2.0. Every tool runs as the calling user : the permission column below is enforced by the `@require_perm` decorator, and scope-based tenancy filters the rows on top of it.

Transport, authentication and client setup are in [../mcp-server.md](../mcp-server.md).

**920 tools** are registered, across **13 modules**. Most entities carry the same surface : `list_*`, `get_*`, `create_*`, `batch_create_*`, `update_*`, `delete_*`, plus `*_transition`, `*_allowed_transitions` and `*_history` when the entity runs a lifecycle.

## Modules

| Module | Tools | Parameter reference |
| --- | --- | --- |
| Assets | 138 | [mcp-tools-assets.md](mcp-tools-assets.md) |
| Compliance | 65 | [mcp-tools-compliance.md](mcp-tools-compliance.md) |
| Governance and context | 130 | [mcp-tools-context.md](mcp-tools-context.md) |
| Business continuity | 45 | [mcp-tools-continuity.md](mcp-tools-continuity.md) |
| Controls | 34 | [mcp-tools-controls.md](mcp-tools-controls.md) |
| Documents | 33 | [mcp-tools-documents.md](mcp-tools-documents.md) |
| General | 25 | [mcp-tools-general.md](mcp-tools-general.md) |
| Incidents | 103 | [mcp-tools-incidents.md](mcp-tools-incidents.md) |
| Reports and management review | 19 | [mcp-tools-reports.md](mcp-tools-reports.md) |
| Risks | 223 | [mcp-tools-risks.md](mcp-tools-risks.md) |
| System and administration | 30 | [mcp-tools-system.md](mcp-tools-system.md) |
| Training and awareness | 33 | [mcp-tools-training.md](mcp-tools-training.md) |
| Trust Center | 42 | [mcp-tools-trust-center.md](mcp-tools-trust-center.md) |

## Assets

| Tool | Permission | Description |
| --- | --- | --- |
| `asset_dependency_allowed_transitions` | `assets.dependency.read` | List the lifecycle transitions the caller may perform on a asset dependency from its current state. |
| `asset_group_allowed_transitions` | `assets.group.read` | List the lifecycle transitions the caller may perform on a asset group from its current state. |
| `attach_certificate_file` | `assets.certificate.update` | Attach or replace the signed PDF of a certificate. The file is sent through the MCP file extension (inline or uploaded); only a PDF of at most 25 MB is accepted, checked on its bytes as the web form does. |
| `attach_contract_file` | `assets.contract.update` | Attach or replace the signed PDF of a contract. The file is sent through the MCP file extension (inline or uploaded); only a PDF of at most 25 MB is accepted, checked on its bytes as the web form does. |
| `batch_create_asset_dependencys` | `assets.dependency.create` | Create or upsert multiple asset dependencys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_asset_groups` | `assets.group.create` | Create or upsert multiple asset groups in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_asset_valuations` | `assets.essential_asset.create` | Create or upsert multiple asset valuations in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_certificates` | `assets.certificate.create` | Create or upsert multiple certificates in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_contracts` | `assets.contract.create` | Create or upsert multiple contracts in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_essential_assets` | `assets.essential_asset.create` | Create or upsert multiple essential assets in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_site_asset_dependencys` | `assets.dependency.create` | Create or upsert multiple site asset dependencys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_site_supplier_dependencys` | `assets.supplier_dependency.create` | Create or upsert multiple site supplier dependencys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_supplier_contacts` | `assets.supplier.create` | Create or upsert multiple supplier contacts in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_supplier_dependencys` | `assets.supplier_dependency.create` | Create or upsert multiple supplier dependencys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_supplier_requirement_reviews` | `assets.supplier.create` | Create or upsert multiple supplier requirement reviews in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_supplier_requirements` | `assets.supplier.create` | Create or upsert multiple supplier requirements in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_supplier_subprocessors` | `assets.supplier.create` | Create or upsert multiple supplier subprocessors in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_supplier_type_requirements` | `assets.config.create` | Create or upsert multiple supplier type requirements in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_supplier_types` | `assets.config.create` | Create or upsert multiple supplier types in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_suppliers` | `assets.supplier.create` | Create or upsert multiple suppliers in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_support_assets` | `assets.support_asset.create` | Create or upsert multiple support assets in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `certificate_allowed_transitions` | `assets.certificate.read` | List the lifecycle transitions the caller may perform on a certificate from its current state. |
| `contract_allowed_transitions` | `assets.contract.read` | List the lifecycle transitions the caller may perform on a contract from its current state. |
| `create_asset_dependency` | `assets.dependency.create` | Create a new asset dependency |
| `create_asset_group` | `assets.group.create` | Create a new asset group |
| `create_asset_valuation` | `assets.essential_asset.create` | Create a new asset valuation |
| `create_certificate` | `assets.certificate.create` | Create a new certificate |
| `create_contract` | `assets.contract.create` | Create a new contract |
| `create_essential_asset` | `assets.essential_asset.create` | Create a new essential asset |
| `create_site_asset_dependency` | `assets.dependency.create` | Create a new site asset dependency |
| `create_site_supplier_dependency` | `assets.supplier_dependency.create` | Create a new site supplier dependency |
| `create_supplier` | `assets.supplier.create` | Create a new supplier. Optionally provide 'image_url' (a public URL pointing to an image file) to set the supplier logo. The image will be downloaded, resized to 128x128, and 64x64, 32x32, 16x16 variants will be generated automatically. Prefer 'image_url' over 'update_supplier_logo' when the logo is available as a URL. |
| `create_supplier_contact` | `assets.supplier.create` | Create a new supplier contact |
| `create_supplier_dependency` | `assets.supplier_dependency.create` | Create a new supplier dependency |
| `create_supplier_requirement` | `assets.supplier.create` | Create a new supplier requirement |
| `create_supplier_requirement_review` | `assets.supplier.create` | Create a new supplier requirement review |
| `create_supplier_subprocessor` | `assets.supplier.create` | Create a new supplier subprocessor |
| `create_supplier_type` | `assets.config.create` | Create a new supplier type |
| `create_supplier_type_requirement` | `assets.config.create` | Create a new supplier type requirement |
| `create_support_asset` | `assets.support_asset.create` | Create a new support asset |
| `delete_asset_dependency` | `assets.dependency.delete` | Delete a asset dependency |
| `delete_asset_group` | `assets.group.delete` | Delete a asset group |
| `delete_asset_valuation` | `assets.essential_asset.delete` | Delete a asset valuation |
| `delete_certificate` | `assets.certificate.delete` | Delete a certificate |
| `delete_contract` | `assets.contract.delete` | Delete a contract |
| `delete_essential_asset` | `assets.essential_asset.delete` | Delete a essential asset |
| `delete_site_asset_dependency` | `assets.dependency.delete` | Delete a site asset dependency |
| `delete_site_supplier_dependency` | `assets.supplier_dependency.delete` | Delete a site supplier dependency |
| `delete_supplier` | `assets.supplier.delete` | Delete a supplier |
| `delete_supplier_contact` | `assets.supplier.delete` | Delete a supplier contact |
| `delete_supplier_dependency` | `assets.supplier_dependency.delete` | Delete a supplier dependency |
| `delete_supplier_requirement` | `assets.supplier.delete` | Delete a supplier requirement |
| `delete_supplier_requirement_review` | `assets.supplier.delete` | Delete a supplier requirement review |
| `delete_supplier_subprocessor` | `assets.supplier.delete` | Delete a supplier subprocessor |
| `delete_supplier_type` | `assets.config.delete` | Delete a supplier type |
| `delete_supplier_type_requirement` | `assets.config.delete` | Delete a supplier type requirement |
| `delete_support_asset` | `assets.support_asset.delete` | Delete a support asset |
| `essential_asset_allowed_transitions` | `assets.essential_asset.read` | List the lifecycle transitions the caller may perform on a essential asset from its current state. |
| `get_asset_dependency` | `assets.dependency.read` | Get a asset dependency by ID |
| `get_asset_dependency_history` | `assets.dependency.read` | Return the change history of a asset dependency: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_asset_group` | `assets.group.read` | Get a asset group by ID |
| `get_asset_group_history` | `assets.group.read` | Return the change history of a asset group: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_asset_valuation` | `assets.essential_asset.read` | Get a asset valuation by ID |
| `get_asset_valuation_history` | `assets.essential_asset.read` | Return the change history of a asset valuation: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_certificate` | `assets.certificate.read` | Get a certificate by ID |
| `get_certificate_history` | `assets.certificate.read` | Return the change history of a certificate: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_contract` | `assets.contract.read` | Get a contract by ID |
| `get_contract_history` | `assets.contract.read` | Return the change history of a contract: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_essential_asset` | `assets.essential_asset.read` | Get a essential asset by ID |
| `get_essential_asset_history` | `assets.essential_asset.read` | Return the change history of a essential asset: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_site_asset_dependency` | `assets.dependency.read` | Get a site asset dependency by ID |
| `get_site_asset_dependency_history` | `assets.dependency.read` | Return the change history of a site asset dependency: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_site_supplier_dependency` | `assets.supplier_dependency.read` | Get a site supplier dependency by ID |
| `get_site_supplier_dependency_history` | `assets.supplier_dependency.read` | Return the change history of a site supplier dependency: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_supplier` | `assets.supplier.read` | Get a supplier by ID |
| `get_supplier_contact` | `assets.supplier.read` | Get a supplier contact by ID |
| `get_supplier_contact_history` | `assets.supplier.read` | Return the change history of a supplier contact: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_supplier_dependency` | `assets.supplier_dependency.read` | Get a supplier dependency by ID |
| `get_supplier_dependency_history` | `assets.supplier_dependency.read` | Return the change history of a supplier dependency: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_supplier_history` | `assets.supplier.read` | Return the change history of a supplier: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_supplier_requirement` | `assets.supplier.read` | Get a supplier requirement by ID |
| `get_supplier_requirement_review` | `assets.supplier.read` | Get a supplier requirement review by ID |
| `get_supplier_subprocessor` | `assets.supplier.read` | Get a supplier subprocessor by ID |
| `get_supplier_subprocessor_history` | `assets.supplier.read` | Return the change history of a supplier subprocessor: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_supplier_type` | `assets.config.read` | Get a supplier type by ID |
| `get_supplier_type_requirement` | `assets.config.read` | Get a supplier type requirement by ID |
| `get_support_asset` | `assets.support_asset.read` | Get a support asset by ID |
| `get_support_asset_history` | `assets.support_asset.read` | Return the change history of a support asset: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `list_asset_dependencys` | `assets.dependency.read` | List asset dependencys with optional search and filters |
| `list_asset_groups` | `assets.group.read` | List asset groups with optional search and filters |
| `list_asset_valuations` | `assets.essential_asset.read` | List asset valuations with optional search and filters |
| `list_certificates` | `assets.certificate.read` | List certificates with optional search and filters |
| `list_contracts` | `assets.contract.read` | List contracts with optional search and filters |
| `list_essential_assets` | `assets.essential_asset.read` | List essential assets with optional search and filters |
| `list_site_asset_dependencys` | `assets.dependency.read` | List site asset dependencys with optional search and filters |
| `list_site_supplier_dependencys` | `assets.supplier_dependency.read` | List site supplier dependencys with optional search and filters |
| `list_supplier_contacts` | `assets.supplier.read` | List supplier contacts with optional search and filters |
| `list_supplier_dependencys` | `assets.supplier_dependency.read` | List supplier dependencys with optional search and filters |
| `list_supplier_requirement_reviews` | `assets.supplier.read` | List supplier requirement reviews with optional search and filters |
| `list_supplier_requirements` | `assets.supplier.read` | List supplier requirements with optional search and filters |
| `list_supplier_subprocessors` | `assets.supplier.read` | List supplier subprocessors with optional search and filters |
| `list_supplier_type_requirements` | `assets.config.read` | List supplier type requirements with optional search and filters |
| `list_supplier_types` | `assets.config.read` | List supplier types with optional search and filters |
| `list_suppliers` | `assets.supplier.read` | List suppliers with optional search and filters |
| `list_support_assets` | `assets.support_asset.read` | List support assets with optional search and filters |
| `site_asset_dependency_allowed_transitions` | `assets.dependency.read` | List the lifecycle transitions the caller may perform on a site asset dependency from its current state. |
| `site_supplier_dependency_allowed_transitions` | `assets.supplier_dependency.read` | List the lifecycle transitions the caller may perform on a site supplier dependency from its current state. |
| `supplier_allowed_transitions` | `assets.supplier.read` | List the lifecycle transitions the caller may perform on a supplier from its current state. |
| `supplier_dependency_allowed_transitions` | `assets.supplier_dependency.read` | List the lifecycle transitions the caller may perform on a supplier dependency from its current state. |
| `support_asset_allowed_transitions` | `assets.support_asset.read` | List the lifecycle transitions the caller may perform on a support asset from its current state. |
| `transition_asset_dependency` | `assets.dependency.read` | Change the lifecycle state of a asset dependency (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_asset_group` | `assets.group.read` | Change the lifecycle state of a asset group (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_certificate` | `assets.certificate.read` | Change the lifecycle state of a certificate (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_contract` | `assets.contract.read` | Change the lifecycle state of a contract (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_essential_asset` | `assets.essential_asset.read` | Change the lifecycle state of a essential asset (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_site_asset_dependency` | `assets.dependency.read` | Change the lifecycle state of a site asset dependency (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_site_supplier_dependency` | `assets.supplier_dependency.read` | Change the lifecycle state of a site supplier dependency (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_supplier` | `assets.supplier.read` | Change the lifecycle state of a supplier (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_supplier_dependency` | `assets.supplier_dependency.read` | Change the lifecycle state of a supplier dependency (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_support_asset` | `assets.support_asset.read` | Change the lifecycle state of a support asset (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `update_asset_dependency` | `assets.dependency.update` | Update an existing asset dependency |
| `update_asset_group` | `assets.group.update` | Update an existing asset group |
| `update_asset_valuation` | `assets.essential_asset.update` | Update an existing asset valuation |
| `update_certificate` | `assets.certificate.update` | Update an existing certificate |
| `update_contract` | `assets.contract.update` | Update an existing contract |
| `update_essential_asset` | `assets.essential_asset.update` | Update an existing essential asset |
| `update_site_asset_dependency` | `assets.dependency.update` | Update an existing site asset dependency |
| `update_site_supplier_dependency` | `assets.supplier_dependency.update` | Update an existing site supplier dependency |
| `update_supplier` | `assets.supplier.update` | Update an existing supplier. Optionally provide 'image_url' (a public URL pointing to an image file) to set or replace the supplier logo. The image will be downloaded, resized to 128x128, and 64x64, 32x32, 16x16 variants will be generated automatically. Prefer 'image_url' over 'update_supplier_logo' when the logo is available as a URL. |
| `update_supplier_contact` | `assets.supplier.update` | Update an existing supplier contact |
| `update_supplier_dependency` | `assets.supplier_dependency.update` | Update an existing supplier dependency |
| `update_supplier_logo` | `assets.supplier.update` | Update a supplier's logo. Provide EITHER a base64 data URI via 'logo' OR a public image URL via 'image_url'. The image is resized to 128x128 and 64x64, 32x32, 16x16 variants are generated automatically. |
| `update_supplier_requirement` | `assets.supplier.update` | Update an existing supplier requirement |
| `update_supplier_requirement_review` | `assets.supplier.update` | Update an existing supplier requirement review |
| `update_supplier_subprocessor` | `assets.supplier.update` | Update an existing supplier subprocessor |
| `update_supplier_type` | `assets.config.update` | Update an existing supplier type |
| `update_supplier_type_requirement` | `assets.config.update` | Update an existing supplier type requirement |
| `update_support_asset` | `assets.support_asset.update` | Update an existing support asset |

## Compliance

| Tool | Permission | Description |
| --- | --- | --- |
| `action_plan_allowed_transitions` | `compliance.action_plan.read` | Get allowed status transitions for an action plan, including permission checks and refusal/cancellation flags. Call this before action_plan_transition to know what is possible. |
| `action_plan_kanban` | `compliance.action_plan.read` | Get action plans grouped by status for kanban board, including workflow transition rules |
| `action_plan_transition` | `compliance.action_plan.update` | Transition an action plan to a new Kanban status. Forward flow: new → to_define → to_validate → to_implement → implementation_to_validate → validated → closed. Refusals (require comment): to_validate → to_define, implementation_to_validate → to_implement. Cancellation: any non-terminal status → cancelled. |
| `action_plan_transitions` | `compliance.action_plan.read` | List transition history for an action plan |
| `batch_create_action_plans` | `compliance.action_plan.create` | Create or upsert multiple action plans in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_frameworks` | `compliance.framework.create` | Create or upsert multiple frameworks in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_requirement_mappings` | `compliance.mapping.create` | Create or upsert multiple requirement mappings in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_requirements` | `compliance.requirement.create` | Create or upsert multiple requirements in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_sections` | `compliance.section.create` | Create or upsert multiple sections in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `create_action_plan` | `compliance.action_plan.create` | Create a new action plan |
| `create_action_plan_comment` | `compliance.action_plan.update` | Create a comment or reply on an action plan |
| `create_assessment_result` | `compliance.assessment.create` | Create a new assessment result |
| `create_compliance_assessment` | `compliance.assessment.create` | Create a new compliance assessment |
| `create_finding` | `compliance.finding.create` | Create a new audit finding |
| `create_framework` | `compliance.framework.create` | Create a new framework |
| `create_requirement` | `compliance.requirement.create` | Create a new requirement |
| `create_requirement_mapping` | `compliance.mapping.create` | Create a new requirement mapping |
| `create_section` | `compliance.section.create` | Create a new section |
| `delete_action_plan` | `compliance.action_plan.delete` | Delete a action plan |
| `delete_assessment_result` | `compliance.assessment.delete` | Delete an assessment result |
| `delete_compliance_assessment` | `compliance.assessment.delete` | Delete a compliance assessment |
| `delete_finding` | `compliance.finding.delete` | Delete a finding |
| `delete_framework` | `compliance.framework.delete` | Delete a framework |
| `delete_requirement` | `compliance.requirement.delete` | Delete a requirement |
| `delete_requirement_mapping` | `compliance.mapping.delete` | Delete a requirement mapping |
| `delete_section` | `compliance.section.delete` | Delete a section |
| `framework_allowed_transitions` | `compliance.framework.read` | List the lifecycle transitions the caller may perform on a framework from its current state. |
| `get_action_plan` | `compliance.action_plan.read` | Get a action plan by ID |
| `get_action_plan_history` | `compliance.action_plan.read` | Return the change history of a action plan: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_assessment_result` | `compliance.assessment.read` | Get an assessment result by ID |
| `get_compliance_assessment` | `compliance.assessment.read` | Get a compliance assessment by ID |
| `get_finding` | `compliance.finding.read` | Get a finding by ID |
| `get_framework` | `compliance.framework.read` | Get a framework by ID |
| `get_framework_compliance_summary` | `compliance.framework.read` | Get compliance summary for a framework, including section-level compliance and status distribution |
| `get_framework_history` | `compliance.framework.read` | Return the change history of a framework: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_overall_compliance_trend` | `compliance.framework.read` | Get the overall compliance (average of the active frameworks the user reaches) on each recorded day of the last N days, oldest first. Points come from the daily compliance snapshots : a day with no snapshot has no point. Same series as GET /api/v1/compliance/frameworks/overall-trend/. |
| `get_requirement` | `compliance.requirement.read` | Get a requirement by ID |
| `get_requirement_history` | `compliance.requirement.read` | Return the change history of a requirement: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_requirement_mapping` | `compliance.mapping.read` | Get a requirement mapping by ID |
| `get_requirement_mapping_history` | `compliance.mapping.read` | Return the change history of a requirement mapping: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_section` | `compliance.section.read` | Get a section by ID |
| `get_section_history` | `compliance.section.read` | Return the change history of a section: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `list_action_plan_comments` | `compliance.action_plan.read` | List comments on an action plan with threaded replies |
| `list_action_plans` | `compliance.action_plan.read` | List action plans with optional search and filters |
| `list_assessment_results` | `compliance.assessment.read` | List assessment results with optional search and filters |
| `list_compliance_assessments` | `compliance.assessment.read` | List compliance assessments with optional search and filters |
| `list_findings` | `compliance.finding.read` | List findings with optional search and filters |
| `list_frameworks` | `compliance.framework.read` | List frameworks with optional search and filters |
| `list_requirement_mappings` | `compliance.mapping.read` | List requirement mappings with optional search and filters |
| `list_requirement_risks` | `compliance.requirement.read` | List all risks linked to a compliance requirement. Returns risk id, reference, name, current_risk_level, priority and status for each linked risk. |
| `list_requirements` | `compliance.requirement.read` | List requirements with optional search and filters |
| `list_sections` | `compliance.section.read` | List sections with optional search and filters |
| `requirement_allowed_transitions` | `compliance.requirement.read` | List the lifecycle transitions the caller may perform on a requirement from its current state. |
| `semantic_search_requirements` | `compliance.requirement.read` | Find framework requirements / controls by MEANING using embeddings (language-agnostic). Use for conceptual / topic questions when an exact reference is not given. Read-only; requires the semantic index to be built (AI_ASSISTANT_SEMANTIC_ENABLED). |
| `transition_action_plan` | `compliance.action_plan.read` | Change the lifecycle state of a action plan (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_framework` | `compliance.framework.read` | Change the lifecycle state of a framework (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_requirement` | `compliance.requirement.read` | Change the lifecycle state of a requirement (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `update_action_plan` | `compliance.action_plan.update` | Update an existing action plan |
| `update_assessment_result` | `compliance.assessment.update` | Update an existing assessment result |
| `update_compliance_assessment` | `compliance.assessment.update` | Update an existing compliance assessment |
| `update_finding` | `compliance.finding.update` | Update an existing audit finding |
| `update_framework` | `compliance.framework.update` | Update an existing framework |
| `update_requirement` | `compliance.requirement.update` | Update an existing requirement |
| `update_requirement_mapping` | `compliance.mapping.update` | Update an existing requirement mapping |
| `update_section` | `compliance.section.update` | Update an existing section |

## Governance and context

| Tool | Permission | Description |
| --- | --- | --- |
| `activity_allowed_transitions` | `context.activity.read` | List the lifecycle transitions the caller may perform on a activity from its current state. |
| `batch_create_activitys` | `context.activity.create` | Create or upsert multiple activitys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_expectations` | `context.expectation.create` | Create or upsert multiple expectations in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_indicator_measurements` | `context.indicator.create` | Create or upsert multiple indicator measurements in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_indicators` | `context.indicator.create` | Create or upsert multiple indicators in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_issues` | `context.issue.create` | Create or upsert multiple issues in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_objectives` | `context.objective.create` | Create or upsert multiple objectives in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_responsibilitys` | `context.role.create` | Create or upsert multiple responsibilitys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_roles` | `context.role.create` | Create or upsert multiple roles in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_scopes` | `context.scope.create` | Create or upsert multiple scopes in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_sites` | `context.site.create` | Create or upsert multiple sites in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_stakeholders` | `context.stakeholder.create` | Create or upsert multiple stakeholders in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_swot_analysiss` | `context.swot.create` | Create or upsert multiple swot analysiss in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_swot_items` | `context.swot.create` | Create or upsert multiple swot items in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_swot_strategys` | `context.swot.create` | Create or upsert multiple swot strategys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `create_activity` | `context.activity.create` | Create a new activity |
| `create_expectation` | `context.expectation.create` | Create a new expectation |
| `create_indicator` | `context.indicator.create` | Create a new indicator |
| `create_indicator_measurement` | `context.indicator.create` | Create a new indicator measurement |
| `create_issue` | `context.issue.create` | Create a new issue |
| `create_objective` | `context.objective.create` | Create a new objective |
| `create_responsibility` | `context.role.create` | Create a new responsibility |
| `create_role` | `context.role.create` | Create a new role |
| `create_scope` | `context.scope.create` | Create a new scope |
| `create_site` | `context.site.create` | Create a new site |
| `create_stakeholder` | `context.stakeholder.create` | Create a new stakeholder |
| `create_stakeholder_feedback` | `context.stakeholder_feedback.create` | Record formal feedback from an interested party (ISO 27001:2022 clause 9.3.2.e). |
| `create_swot_analysis` | `context.swot.create` | Create a new swot analysis |
| `create_swot_item` | `context.swot.create` | Create a new swot item |
| `create_swot_strategy` | `context.swot.create` | Create a new swot strategy |
| `create_tag` | `context.scope.create` | Create a tag |
| `delete_activity` | `context.activity.delete` | Delete a activity |
| `delete_expectation` | `context.expectation.delete` | Delete a expectation |
| `delete_indicator` | `context.indicator.delete` | Delete a indicator |
| `delete_indicator_measurement` | `context.indicator.delete` | Delete a indicator measurement |
| `delete_issue` | `context.issue.delete` | Delete a issue |
| `delete_objective` | `context.objective.delete` | Delete a objective |
| `delete_responsibility` | `context.role.delete` | Delete a responsibility |
| `delete_role` | `context.role.delete` | Delete a role |
| `delete_scope` | `context.scope.delete` | Delete a scope |
| `delete_site` | `context.site.delete` | Delete a site |
| `delete_stakeholder` | `context.stakeholder.delete` | Delete a stakeholder |
| `delete_stakeholder_feedback` | `context.stakeholder_feedback.delete` | Delete a stakeholder feedback. |
| `delete_swot_analysis` | `context.swot.delete` | Delete a swot analysis |
| `delete_swot_item` | `context.swot.delete` | Delete a swot item |
| `delete_swot_strategy` | `context.swot.delete` | Delete a swot strategy |
| `delete_tag` | `context.scope.delete` | Delete a tag |
| `expectation_allowed_transitions` | `context.expectation.read` | List the lifecycle transitions the caller may perform on a expectation from its current state. |
| `get_activity` | `context.activity.read` | Get a activity by ID |
| `get_activity_history` | `context.activity.read` | Return the change history of a activity: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_expectation` | `context.expectation.read` | Get a expectation by ID |
| `get_expectation_history` | `context.expectation.read` | Return the change history of a expectation: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_indicator` | `context.indicator.read` | Get a indicator by ID |
| `get_indicator_history` | `context.indicator.read` | Return the change history of a indicator: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_indicator_measurement` | `context.indicator.read` | Get a indicator measurement by ID |
| `get_issue` | `context.issue.read` | Get a issue by ID |
| `get_issue_history` | `context.issue.read` | Return the change history of a issue: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_objective` | `context.objective.read` | Get a objective by ID |
| `get_objective_history` | `context.objective.read` | Return the change history of a objective: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_responsibility` | `context.role.read` | Get a responsibility by ID |
| `get_responsibility_history` | `context.role.read` | Return the change history of a responsibility: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_role` | `context.role.read` | Get a role by ID |
| `get_role_history` | `context.role.read` | Return the change history of a role: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_scope` | `context.scope.read` | Get a scope by ID |
| `get_scope_history` | `context.scope.read` | Return the change history of a scope: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_site` | `context.site.read` | Get a site by ID |
| `get_site_history` | `context.site.read` | Return the change history of a site: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_stakeholder` | `context.stakeholder.read` | Get a stakeholder by ID |
| `get_stakeholder_feedback` | `context.stakeholder_feedback.read` | Get a stakeholder feedback by ID, with its completeness : what its page lists under 'To complete' (the severity to assess, the response to write once it is addressed). |
| `get_stakeholder_history` | `context.stakeholder.read` | Return the change history of a stakeholder: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_swot_analysis` | `context.swot.read` | Get a swot analysis by ID |
| `get_swot_analysis_history` | `context.swot.read` | Return the change history of a swot analysis: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_swot_item` | `context.swot.read` | Get a swot item by ID |
| `get_swot_item_history` | `context.swot.read` | Return the change history of a swot item: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_swot_strategy` | `context.swot.read` | Get a swot strategy by ID |
| `get_swot_strategy_history` | `context.swot.read` | Return the change history of a swot strategy: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `indicator_allowed_transitions` | `context.indicator.read` | List the lifecycle transitions the caller may perform on a indicator from its current state. |
| `issue_allowed_transitions` | `context.issue.read` | List the lifecycle transitions the caller may perform on a issue from its current state. |
| `list_activitys` | `context.activity.read` | List activitys with optional search and filters |
| `list_expectations` | `context.expectation.read` | List expectations with optional search and filters |
| `list_indicator_measurements` | `context.indicator.read` | List indicator measurements with optional search and filters |
| `list_indicators` | `context.indicator.read` | List indicators with optional search and filters |
| `list_issues` | `context.issue.read` | List issues with optional search and filters |
| `list_objectives` | `context.objective.read` | List objectives with optional search and filters |
| `list_responsibilitys` | `context.role.read` | List responsibilitys with optional search and filters |
| `list_roles` | `context.role.read` | List roles with optional search and filters |
| `list_scopes` | `context.scope.read` | List scopes with optional search and filters |
| `list_sites` | `context.site.read` | List sites with optional search and filters |
| `list_stakeholder_feedback` | `context.stakeholder_feedback.read` | List formal stakeholder feedback (ISO 27001:2022 clause 9.3.2.e). |
| `list_stakeholders` | `context.stakeholder.read` | List stakeholders with optional search and filters |
| `list_swot_analysiss` | `context.swot.read` | List swot analysiss with optional search and filters |
| `list_swot_items` | `context.swot.read` | List swot items with optional search and filters |
| `list_swot_strategys` | `context.swot.read` | List swot strategys with optional search and filters |
| `list_tags` | `context.scope.read` | List all tags |
| `objective_allowed_transitions` | `context.objective.read` | List the lifecycle transitions the caller may perform on a objective from its current state. |
| `role_allowed_transitions` | `context.role.read` | List the lifecycle transitions the caller may perform on a role from its current state. |
| `scope_allowed_transitions` | `context.scope.read` | List the lifecycle transitions the caller may perform on a scope from its current state. |
| `site_allowed_transitions` | `context.site.read` | List the lifecycle transitions the caller may perform on a site from its current state. |
| `stakeholder_allowed_transitions` | `context.stakeholder.read` | List the lifecycle transitions the caller may perform on a stakeholder from its current state. |
| `swot_analysis_allowed_transitions` | `context.swot.read` | List the lifecycle transitions the caller may perform on a swot analysis from its current state. |
| `swot_item_allowed_transitions` | `context.swot.read` | List the lifecycle transitions the caller may perform on a swot item from its current state. |
| `swot_strategy_allowed_transitions` | `context.swot.read` | List the lifecycle transitions the caller may perform on a swot strategy from its current state. |
| `transition_activity` | `context.activity.read` | Change the lifecycle state of a activity (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_expectation` | `context.expectation.read` | Change the lifecycle state of a expectation (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_indicator` | `context.indicator.read` | Change the lifecycle state of a indicator (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_issue` | `context.issue.read` | Change the lifecycle state of a issue (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_objective` | `context.objective.read` | Change the lifecycle state of a objective (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_role` | `context.role.read` | Change the lifecycle state of a role (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_scope` | `context.scope.read` | Change the lifecycle state of a scope (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_site` | `context.site.read` | Change the lifecycle state of a site (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_stakeholder` | `context.stakeholder.read` | Change the lifecycle state of a stakeholder (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_stakeholder_feedback` | `context.stakeholder_feedback.read` | Change the lifecycle step of a stakeholder feedback (draft -> pending -> validated -> archived). Submitting asks for context.stakeholder_feedback.update, validating and archiving for context.stakeholder_feedback.approve. |
| `transition_swot_analysis` | `context.swot.read` | Change the lifecycle state of a swot analysis (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_swot_item` | `context.swot.read` | Change the lifecycle state of a swot item (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_swot_strategy` | `context.swot.read` | Change the lifecycle state of a swot strategy (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `update_activity` | `context.activity.update` | Update an existing activity |
| `update_expectation` | `context.expectation.update` | Update an existing expectation |
| `update_indicator` | `context.indicator.update` | Update an existing indicator |
| `update_indicator_measurement` | `context.indicator.update` | Update an existing indicator measurement |
| `update_issue` | `context.issue.update` | Update an existing issue |
| `update_objective` | `context.objective.update` | Update an existing objective |
| `update_responsibility` | `context.role.update` | Update an existing responsibility |
| `update_role` | `context.role.update` | Update an existing role |
| `update_scope` | `context.scope.update` | Update an existing scope |
| `update_site` | `context.site.update` | Update an existing site |
| `update_stakeholder` | `context.stakeholder.update` | Update an existing stakeholder |
| `update_stakeholder_feedback` | `context.stakeholder_feedback.update` | Update a stakeholder feedback : what was received, its assessment (sentiment, severity) and its handling (status, response, linked issues and expectations). 'status' is the handling (new\|under_review\|addressed\|closed), not the lifecycle step : move that with transition_stakeholder_feedback. |
| `update_swot_analysis` | `context.swot.update` | Update an existing swot analysis |
| `update_swot_item` | `context.swot.update` | Update an existing swot item |
| `update_swot_strategy` | `context.swot.update` | Update an existing swot strategy |

## Business continuity

| Tool | Permission | Description |
| --- | --- | --- |
| `activate_continuity_plan` | `continuity.activation.create` | Activate an active continuity plan (RG-BCM-16) : opens the activation log and notifies the plan owner and the users of the steps' roles (RG-BCM-19). A plan has at most one active activation. |
| `add_activation_log_entry` | `continuity.activation.update` | Append a line to the log of an active activation (RG-BCM-17). Give step_id to mark a recovery step reached, once. The log is never edited. |
| `add_bia_entry` | `continuity.bia.update` | Add an entry to a draft business impact analysis : one activity or one essential asset (RG-BCM-01), its impact scores, MTD, RTO, RPO and dependencies. Requires continuity.bia.update : an entry is part of its analysis. |
| `add_recovery_step` | `continuity.plan.update` | Add a recovery step to a draft plan (RG-BCM-07, RG-BCM-08). Target times grow with the order. Requires continuity.plan.update. |
| `business_impact_analysis_allowed_transitions` | `continuity.bia.read` | List the lifecycle transitions the caller may perform on a business impact analysis from its current state. |
| `continuity_exercise_allowed_transitions` | `continuity.exercise.read` | List the lifecycle transitions the caller may perform on a continuity exercise from its current state. |
| `continuity_plan_allowed_transitions` | `continuity.plan.read` | List the lifecycle transitions the caller may perform on a continuity plan from its current state. |
| `create_business_impact_analysis` | `continuity.bia.create` | Create a draft business impact analysis. Only the name is required; add its entries with add_bia_entry, then submit it with transition_business_impact_analysis(target_state='in_review'). Validating it (target_state='validated') writes the MTD, RTO and RPO of its essential assets (RG-BCM-05). |
| `create_continuity_exercise` | `continuity.exercise.create` | Plan an exercise of an active plan. Record its results with update_continuity_exercise, then freeze them with transition_continuity_exercise(target_state='conducted'); validating it (target_state='validated') moves the next exercise date of the plan (RG-BCM-13). |
| `create_continuity_plan` | `continuity.plan.create` | Create a draft continuity plan. The name and the type are required; add its steps with add_recovery_step, then submit it with transition_continuity_plan(target_state='in_review') and approve it (target_state='active'). An active plan is changed by revising it (target_state='draft', comment). |
| `delete_bia_entry` | `continuity.bia.update` | Remove an entry while its analysis is a draft (RG-BCM-04). |
| `delete_business_impact_analysis` | `continuity.bia.delete` | Delete a draft business impact analysis and its entries. Past its draft it is archived instead. |
| `delete_continuity_exercise` | `continuity.exercise.delete` | Delete a planned exercise. Once conducted it is kept; a planned one can also be cancelled. |
| `delete_continuity_plan` | `continuity.plan.delete` | Delete a draft continuity plan and its steps. Past its draft it is retired instead. |
| `delete_recovery_step` | `continuity.plan.update` | Remove a recovery step while its plan is a draft (RG-BCM-08). |
| `get_activation_log` | `continuity.activation.read` | Read the write-once log of an activation, oldest first (RG-BCM-17). |
| `get_business_impact_analysis` | `continuity.bia.read` | Get a business impact analysis with its figures and what it still needs before it is submitted ('completeness'). List its entries with list_bia_entries(analysis_id=...). |
| `get_business_impact_analysis_history` | `continuity.bia.read` | Return the change history of a business impact analysis : field changes and lifecycle transitions with their comments. |
| `get_continuity_exercise` | `continuity.exercise.read` | Get a continuity exercise with its results, whether the objective was met and the finding raised from it. |
| `get_continuity_exercise_history` | `continuity.exercise.read` | Return the change history of a continuity exercise : field changes and lifecycle transitions with their comments. |
| `get_continuity_plan` | `continuity.plan.read` | Get a continuity plan with its ordered recovery steps, its coverage, its feasibility and what it still needs before it is submitted ('completeness'). |
| `get_continuity_plan_history` | `continuity.plan.read` | Return the change history of a continuity plan : field changes and lifecycle transitions with their comments. |
| `get_plan_activation` | `continuity.activation.read` | Get an activation of a continuity plan. Read its log with get_activation_log. |
| `get_plan_activation_history` | `continuity.activation.read` | Return the change history of a plan activation : field changes and lifecycle transitions with their comments. |
| `get_plan_feasibility` | `continuity.plan.read` | Compare the recovery time of a plan (the latest step target, in minutes) with the smallest RTO of the targets it covers in the latest validated analysis (RG-BCM-10). |
| `list_bia_entries` | `continuity.bia.read` | List the entries of the business impact analyses : target, MTD, RTO, RPO, worst impact and suggested MTD. |
| `list_business_impact_analyses` | `continuity.bia.read` | List the business impact analyses (BIA) : status, owner, number of entries, validation and review dates. |
| `list_continuity_exercises` | `continuity.exercise.read` | List the continuity exercises : plan, type, dates, outcome and whether the objective was met. |
| `list_continuity_plans` | `continuity.plan.read` | List the continuity plans : type, owner, recovery time, next exercise date, exercise overdue and RTO not met flags. |
| `list_exercise_overdue_plans` | `continuity.plan.read` | List the active plans whose next exercise date has passed (RG-BCM-13). |
| `list_plan_activations` | `continuity.activation.read` | List the activations of the continuity plans : plan, incident, when, by whom, stand-down and achieved recovery time. |
| `list_recovery_steps` | `continuity.plan.read` | List the recovery steps of the plans, in order. |
| `plan_activation_allowed_transitions` | `continuity.activation.read` | List the lifecycle transitions the caller may perform on a plan activation from its current state. |
| `raise_finding_from_exercise` | `continuity.exercise.approve` | Raise a finding from a validated exercise whose outcome is partial or fail (RG-BCM-15), its lessons learned as the description. Once per exercise. Requires continuity.exercise.approve. |
| `reorder_recovery_steps` | `continuity.plan.update` | Put the steps of a draft plan in a new order : give every step of the plan, once, first to last. |
| `stand_down_activation` | `continuity.activation.update` | Stand an activation down (RG-BCM-18) : stamps who and when and the achieved recovery time (activation to the last step reached). |
| `transition_business_impact_analysis` | `continuity.bia.read` | Change the lifecycle state of a business impact analysis. The transition is checked against its lifecycle : required permission, mandatory comment and the gates of module 10 (what the record still needs). |
| `transition_continuity_exercise` | `continuity.exercise.read` | Change the lifecycle state of a continuity exercise. The transition is checked against its lifecycle : required permission, mandatory comment and the gates of module 10 (what the record still needs). |
| `transition_continuity_plan` | `continuity.plan.read` | Change the lifecycle state of a continuity plan. The transition is checked against its lifecycle : required permission, mandatory comment and the gates of module 10 (what the record still needs). |
| `transition_plan_activation` | `continuity.activation.read` | Change the lifecycle state of a plan activation. The transition is checked against its lifecycle : required permission, mandatory comment and the gates of module 10 (what the record still needs). |
| `update_bia_entry` | `continuity.bia.update` | Update an entry while its analysis is a draft (RG-BCM-04). |
| `update_business_impact_analysis` | `continuity.bia.update` | Update a draft business impact analysis (RG-BCM-04). Past its draft it is refused : send it back with transition_business_impact_analysis first. |
| `update_continuity_exercise` | `continuity.exercise.update` | Update an exercise. Its results are frozen once recorded (RG-BCM-12). |
| `update_continuity_plan` | `continuity.plan.update` | Update a draft continuity plan (RG-BCM-08). On an active plan only exercise_frequency_months is accepted : revise the plan first. |
| `update_recovery_step` | `continuity.plan.update` | Update a recovery step while its plan is a draft (RG-BCM-08). |

## Controls

| Tool | Permission | Description |
| --- | --- | --- |
| `add_control_test_run_evidence` | `controls.test.update` | Attach an evidence file to a control test run while it is in progress (RG-CTL-13). The file is sent through the MCP file extension (inline or uploaded); Cairn stamps its size and SHA-256, and the file can no longer change once the run is submitted. Accepted : .pdf, .doc, .docx, .xls, .xlsx, .csv, .txt, .log, .json, .xml, .eml, .msg, .png, .jpg, .jpeg, .zip, .gz, .7z, .odt, .ods, up to 25 MB. |
| `batch_create_control_test_runs` | `controls.test.create` | Record several runs (in progress) in one call (max 500). Every test_id must be an active test within the caller's scopes, or nothing is created. |
| `batch_create_control_tests` | `controls.test.create` | Create or upsert several draft control tests in one call (max 500). Every control_id must be a control within the caller's scopes and not retired, or nothing is created. |
| `batch_create_controls` | `controls.control.create` | Create or upsert several proposed controls in one call (max 500). Every link must be within the caller's scopes and linkable, or nothing is created. Pass 'match_on' (e.g. ["name"]) to update matching controls instead of duplicating them. |
| `control_allowed_transitions` | `controls.control.read` | List the lifecycle transitions the caller may perform on a control from its current state. |
| `control_test_allowed_transitions` | `controls.test.read` | List the lifecycle transitions the caller may perform on a control test from its current state. |
| `control_test_run_allowed_transitions` | `controls.test.read` | List the lifecycle transitions the caller may perform on a control test run from its current state. |
| `create_control` | `controls.control.create` | Create a proposed (draft) control: a durable practice the organisation operates, with its theme, nature, owner, scopes and links to requirements, risks, treatment plans, PACS measures, support assets, objectives and documents. Only its name is required: get_control returns what it still needs ('completeness'), and its description is asked before it is planned or declared implemented. Effectiveness is derived from validated test runs and cannot be set. Plan it or declare it implemented with transition_control. To bootstrap a register from a framework, prefer create_controls_from_requirements. |
| `create_control_test` | `controls.test.create` | Create a draft test of a control: method, procedure, acceptance criteria, frequency and default tester. Only the control and the name are required : get_control_test lists what the test still needs ('completeness'). Activate it with transition_control_test(target_state='active') once the control is planned or implemented and the procedure and acceptance criteria are written (RG-CTL-06); the next due date is then derived (RG-CTL-07). |
| `create_control_test_run` | `controls.test.create` | Record a run (in progress) of an active control test. Fill the result and observations, attach evidence through the web form, then submit it with transition_control_test_run(target_state='in_review'): from then on its content is frozen (RG-CTL-09) and someone other than its performer validates it (RG-CTL-11). |
| `create_controls_from_requirements` | `controls.control.create` | Bootstrap a control register from a framework (RG-CTL-05): for each selected applicable requirement that no control covers yet, create one proposed (draft) control named after the requirement, with its description as a starting point, the requirement linked and the framework's scopes. Requirements already covered (by a control in any step) or not applicable are skipped and reported; existing controls are never linked. Needs controls.control.create and compliance.framework.read on a framework within your scopes. |
| `delete_control` | `controls.control.delete` | Delete a proposed (draft) control that has no test. A control past draft, or with tests, is retired instead with transition_control(target_state='archived', comment=...). |
| `delete_control_test` | `controls.test.delete` | Delete a draft control test that has no run. An active test is retired instead with transition_control_test(target_state='archived', comment=...). |
| `delete_control_test_run` | `controls.test.delete` | Delete a run that is still in progress (draft), with its evidence. A submitted or validated run is withdrawn instead with transition_control_test_run(target_state='archived', comment=...) and stays readable. |
| `get_control` | `controls.control.read` | Get a control by ID |
| `get_control_effectiveness` | `controls.control.read` | Explain a control's effectiveness (RG-CTL-14): the derived verdict (effective, partially_effective, not_effective, not_tested) and its date, and, for each active test, its latest validated run (result, date, reviewer) and next due date. 'is_effectiveness_stale' is true when the verdict rests on an overdue test (RG-CTL-15): the last verdict is kept, never silently downgraded. |
| `get_control_history` | `controls.control.read` | Return the change history of a control: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_control_test` | `controls.test.read` | Get a control test by ID |
| `get_control_test_history` | `controls.test.read` | Return the change history of a control test: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_control_test_run` | `controls.test.read` | Get one control test run by ID: result, period, sample, observations, performer, review stamps, the finding raised from it, its evidence files (name, size, SHA-256 and the permission-checked download URL; the bytes themselves are not returned) and what it still needs before it is submitted ('completeness'). |
| `get_control_test_run_history` | `controls.test.read` | Return the change history of a control test run: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_requirement_coverage` | `controls.control.read` | Read how a framework is covered by controls, the data behind the Statement of Applicability (RG-CTL-18): for each applicable, reportable requirement, its planned or implemented controls with their state and effectiveness, and an implementation summary (implemented, partial, planned, none). Proposed and retired controls never count; only the controls within your scopes are listed. 'totals' counts requirements per summary. |
| `list_control_test_runs` | `controls.test.read` | List control test runs with optional search and filters |
| `list_control_tests` | `controls.test.read` | List control tests with optional search and filters |
| `list_controls` | `controls.control.read` | List controls with optional search and filters |
| `list_my_control_tests_due` | `controls.test.read` | List the active control tests the authenticated user has to perform soon: those they are the tester of, or whose control they own when the test has no tester (the reminder recipients). Includes overdue tests; soonest due first. Record a run with create_control_test_run(test_id=...). |
| `list_overdue_control_tests` | `controls.test.read` | List the active control tests whose next due date has passed (RG-CTL-07), oldest due first, within your scopes: the control, the tester, the due date and the latest validated run. Overdue is derived, never a lifecycle step. |
| `raise_finding_from_run` | `controls.test.approve` | Raise a finding in the nonconformity register from a validated partial or failed test run (RG-CTL-16): source 'control_test', linked to the run, the run's observations as its description, the control's requirements as its related requirements, and the authenticated user as the person who raised it. Offered once per run: a second call is refused. The finding type is a judgement the caller makes. |
| `transition_control` | `controls.control.read` | Change the lifecycle state of a control (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_control_test` | `controls.test.read` | Change the lifecycle state of a control test (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_control_test_run` | `controls.test.read` | Move a test run through its lifecycle, as the authenticated user: 'in_review' (submit; needs a result, and observations for a partial or failed one, RG-CTL-10), 'draft' (send back, approve, comment required), 'validated' (approve; refused to the run's performer, superusers included, RG-CTL-11; recomputes the test's next due date and the control's effectiveness, RG-CTL-12), 'archived' (withdraw a validated run or cancel a draft, comment required). |
| `update_control` | `controls.control.update` | Update a control's identity and links (any step but retired). Each *_ids array replaces the current links; links already in place survive their target leaving a linkable step. Effectiveness, its date and the lifecycle step are not writable: use transition_control. |
| `update_control_test` | `controls.test.update` | Update a control test. Changing the frequency or the first due date recomputes the derived next due date. The control cannot change once the test has runs. The lifecycle step is not writable: use transition_control_test. |
| `update_control_test_run` | `controls.test.update` | Update a run while it is in progress (draft). From 'in_review' on its content (performer, date, period, sample, result, observations) is frozen and any change is refused (RG-CTL-09). The test a run belongs to never changes. |

## Documents

| Tool | Permission | Description |
| --- | --- | --- |
| `acknowledgement_campaign_allowed_transitions` | `documents.acknowledgement.read` | List the lifecycle transitions the caller may perform on a acknowledgement campaign from its current state. |
| `add_campaign_newcomers` | `documents.acknowledgement.update` | Re-resolve the audience of a running acknowledgement campaign (RG-DOC-15): creates a pending row, and sends the request, to every user, group member or role assignee who has no row yet. Existing rows are never touched. Recorded in the campaign history. |
| `batch_create_acknowledgement_campaigns` | `documents.acknowledgement.create` | Create or upsert several draft acknowledgement campaigns in one call (max 500). Every policy_version_id must be within the caller's scopes, or nothing is created. |
| `batch_create_policy_versions` | `documents.policy.create` | Create or upsert several draft document versions in one call (max 500). Every policy_id must be a document within the caller's scopes, or nothing is created. Pass 'match_on' (e.g. ["policy_id", "version_label"]) to update matching drafts instead of duplicating them; a submitted version refuses any content change. |
| `batch_create_policys` | `documents.policy.create` | Create or upsert multiple policys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `create_acknowledgement_campaign` | `documents.acknowledgement.create` | Create a draft acknowledgement campaign asking an audience (users, groups, roles) to confirm they have read one version of a document. With no audience given, it takes the roles the document is addressed to. Nothing is sent until the campaign is launched with transition_acknowledgement_campaign(target_state='running'), which requires the version to be in force and an audience, and resolves it once into one row per active person; get_acknowledgement_campaign lists what is still missing ('completeness'). |
| `create_policy` | `documents.policy.create` | Create a new policy |
| `create_policy_version` | `documents.policy.create` | Create a draft version of a document. Prefer new_policy_version, which proposes the next label and copies the content of the version in force. The PDF is attached through the web form only. |
| `delete_acknowledgement_campaign` | `documents.acknowledgement.delete` | Delete a acknowledgement campaign |
| `delete_policy` | `documents.policy.delete` | Delete a policy |
| `delete_policy_version` | `documents.policy.delete` | Delete a policy version |
| `excuse_policy_acknowledgement` | `documents.acknowledgement.update` | Excuse a pending acknowledgement row (a leaver, a long absence) with a mandatory reason (RG-DOC-19). The row leaves the completion rate's denominator and keeps its history; it can never be changed again. |
| `get_acknowledgement_campaign` | `documents.acknowledgement.read` | Get a acknowledgement campaign by ID |
| `get_acknowledgement_campaign_history` | `documents.acknowledgement.read` | Return the change history of a acknowledgement campaign: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_campaign_progress` | `documents.acknowledgement.read` | Read the progress of an acknowledgement campaign: rows by status (pending, acknowledged, excused, expired, total) and the completion rate, an integer percentage computed as acknowledged / (all rows - excused rows) (RG-DOC-19), frozen once the campaign closes. |
| `get_policy` | `documents.policy.read` | Get a policy by ID |
| `get_policy_history` | `documents.policy.read` | Return the change history of a policy: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_policy_in_force` | `documents.policy.read` | Read the version of a document that is currently in force: its full content, label, approval (who approved it and when), effective date and PDF integrity hash, plus the document's next review date. 'version_in_force' is null when the document has none (never approved, withdrawn or retired). |
| `get_policy_version` | `documents.policy.read` | Get one document version by ID with its full rich-text content, change summary, approval (who, when, effective from), supersession, and the SHA-256 and download URL of its PDF when one is attached. The PDF bytes themselves are not returned. |
| `get_policy_version_history` | `documents.policy.read` | Return the change history of a policy version: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `list_acknowledgement_campaigns` | `documents.acknowledgement.read` | List acknowledgement campaigns with optional search and filters |
| `list_policy_versions` | `documents.policy.read` | List policy versions with optional search and filters |
| `list_policys` | `documents.policy.read` | List policys with optional search and filters |
| `new_policy_version` | `documents.policy.update` | Draft the next version of a document from its version in force (RG-DOC-05): proposes the next label (minor: 1.2 -> 1.3, major: 1.2 -> 2.0), copies the in-force content and PDF into a new draft, and leaves the change summary empty (write it before submitting). On a document with no version yet it drafts 1.0. Then edit it with update_policy_version and submit it with transition_policy_version(target_state='in_review'). |
| `policy_allowed_transitions` | `documents.policy.read` | List the lifecycle transitions the caller may perform on a policy from its current state. |
| `policy_version_allowed_transitions` | `documents.policy.read` | List the lifecycle transitions the caller may perform on a policy version from its current state. |
| `record_policy_review` | `documents.policy.approve` | Record that an active document was reviewed and needs no change (RG-DOC-13): stamps the review date and reviewer, recomputes the next review date from today, and records the comment in the document history. Closes a review cycle without issuing a new version. |
| `transition_acknowledgement_campaign` | `documents.acknowledgement.read` | Change the lifecycle state of a acknowledgement campaign (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_policy` | `documents.policy.read` | Change the lifecycle state of a policy (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_policy_version` | `documents.policy.read` | Change the lifecycle state of a policy version (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `update_acknowledgement_campaign` | `documents.acknowledgement.update` | Update an acknowledgement campaign. Everything is editable in draft; once launched, the target version, the statement and the audience are fixed (RG-DOC-15) and only the name, message, due date and scopes may change. |
| `update_policy` | `documents.policy.update` | Update an existing policy |
| `update_policy_version` | `documents.policy.update` | Update a document version. While the version is a draft, its label, content, change summary and effective date are editable. From 'in_review' onward the content, label and change summary are frozen (RG-DOC-02) and any change to them is refused. The document a version belongs to never changes. |

## General

| Tool | Permission | Description |
| --- | --- | --- |
| `acknowledge_policy_version` | - | Acknowledge, as the authenticated user, a document version one has been asked to read (RG-DOC-16 / RG-DOC-17). Records the time, the confirmed statement and the 'mcp' channel on a write-once row. Only the addressee can acknowledge their own row: nobody, an administrator included, can acknowledge on someone else's behalf. Only act on the user's explicit confirmation that they have read the document. |
| `ask_assistant` | - | Ask Cairn's natural-language assistant a read-only question about GRC data (e.g. 'Which decisions were made at the last management review?'). Requires the optional AI assistant to be enabled (AI_ASSISTANT_ENABLED). The answer cites real records; data access enforces the caller's permissions. |
| `check_for_updates` | - | Report whether a newer Cairn release is published than the one this instance runs. Returns 'state' ('outdated', 'current', 'unknown' when GitHub cannot be reached or the build carries no release number, 'disabled' when the check is switched off), the running version, the latest published version and the URL of its release notes. |
| `create_saved_filter` | - | Save a named list filter for the current user. `query` is the list's filter query string; `view_key` is the list key (e.g. context.issue). |
| `delete_saved_filter` | - | Delete one of the current user's saved list filters by id. |
| `describe_rest_api` | - | Describe the REST API of this instance (/api/v1/) from its OpenAPI 3 schema, the one served at /api/v1/schema/ and shown at /api/v1/docs/. Without operation_id : the list of operations (operation_id, method, path, tags, summary), narrowed by path_prefix and method, with 'count' and 'truncated'. With operation_id : that operation in full (parameters, request body, answers) and every component schema it references. A successful answer of the API is wrapped as {"status": "success", "data": ...}; a list is paginated and adds "meta". Every request acts as the person signed in, with their permissions and scopes. |
| `get_accessibility_statement` | - | Read what Cairn states about its own accessibility, as the About dialog shows it : 'standard', 'version' and 'level' (the level the product is built to meet), 'conformance' ('not_assessed' until a person has evaluated the product against every criterion; otherwise 'fully_conformant', 'partially_conformant' or 'non_conformant'), 'target' and 'limits' (the two sentences of the statement), 'checks' (the automated checks run on every change, each with the file of the repository that runs it) and 'report_url' (where to report a barrier). Automated checks never prove conformance : do not report the product as conformant unless 'conformance' says so. |
| `get_dashboard_layout` | - | Get the currently authenticated user's home-dashboard widget layout (ordered list of {key, id, size, visible, zone, params}) and the catalogue of available widgets with their allowed sizes. `id` is the widget type and `key` is the per-instance id. A size is a 'WxH' tile token: width W in 1..4 quarter-columns (1=1/4 .. 4=full width) by height H in 1..4 fixed row units, e.g. '2x1' or '4x2'. A widget with `multiple: true` (e.g. 'indicator') can appear several times, each instance carrying its own `params` (the indicator widget takes `{indicator: <id>, show_chart: bool}`). |
| `get_glossary` | - | The vocabulary of the application : each notion under the one name the interface gives it (essential asset, stakeholder, control...), a plain definition, the other names people know it by, and the acronyms spelled out (ISMS, RTO, SPOF...). Use it to speak the words the user sees on screen, and to map a word they use (asset, audit, CIA) to the name the product uses. No permission required : it holds no record. |
| `get_me` | - | Get information about the currently authenticated user, including capability flags: 'can_override_import_dates' (may set created_at / updated_at on import) and 'can_create_users'. |
| `get_module_completeness` | - | Get how complete each module is for the authenticated user, least complete first (the dashboard's Completeness by module widget). Each entry is {key, label, icon, complete, total, percent, blocking, actions}: `complete` records out of `total` records the user may reach in the module's registers (archived ones left out), `percent` the rounded share, `blocking` the records a blocking requirement holds back, and `actions` the first blocking requirements as {record, url, action}. A module with no record to complete is left out. |
| `help` | - | Get usage documentation for the Cairn MCP server. Call without arguments for the full guide, or with a topic for focused help. Topics: context, assets, compliance, risks, incidents, documents, training, controls, continuity, batch, workflow, permissions, examples, users |
| `kanban_board` | - | Get the unified To do / Doing / Done board aggregating action plans, treatment actions, audits and risk assessments (read-only) |
| `list_dependencies` | - | List the third-party open source components this Cairn instance is built on : name, owner (the organisation publishing it), resolved version, official repository URL and what each one is used for. Same registry as the About modal. Optionally filtered by group. |
| `list_my_pending_acknowledgements` | - | List the documents the authenticated user has been asked to acknowledge and has not yet, soonest deadline first: the campaign, the document and version, the due date, and the exact statement to confirm. Needs no permission: every user sees their own requests. Read the text with get_policy_version(policy_version_id) before acknowledging. |
| `list_my_trainings` | - | List the trainings of the authenticated user: the enrolments still to complete (soonest deadline first, with the statement to confirm when the course allows self-attestation), the competencies their roles and groups require with their status and validity, and their last 50 completed, failed, excused or expired enrolments. Needs no permission: every user sees their own. |
| `list_notifications` | - | List the currently authenticated user's in-app notifications (most recent first), with the unread count. Set unread_only=true to only return unread notifications. |
| `list_policy_acknowledgements` | - | List acknowledgement rows (one per addressee and campaign): the caller's own rows, plus the rows of the campaigns within their scopes when they hold documents.acknowledgement.read. Rows are write-once evidence and have no update or delete tool. |
| `list_saved_filters` | - | List the current user's saved list filters (own + shared). Optional view_key (e.g. 'context.issue') narrows to one list. |
| `list_training_enrolments` | - | List training enrolments (one per person and campaign): the caller's own, plus those of the campaigns within their scopes when they hold training.campaign.read. Enrolments are evidence and have no create, update or delete tool: record_training_completion, self_attest_training, excuse_enrolment and import_training_completions are their only write paths. |
| `mark_all_notifications_read` | - | Mark all of the authenticated user's unread notifications as read. |
| `mark_notification_read` | - | Mark one of the authenticated user's notifications as read. |
| `self_attest_training` | - | Declare, as the authenticated user, that one has completed a training one is enrolled in (RG-TRN-08), when its course allows self-attestation. Records today's date, the confirmed statement and the 'self' channel on a write-once enrolment. Only the addressee can self-attest. Only act on the user's explicit confirmation that they completed it. |
| `update_dashboard_layout` | - | Replace the currently authenticated user's home-dashboard widget layout. Pass `layout` as an ordered list of {key, id, size, visible, zone, params} instances; use get_dashboard_layout first to discover widget ids, allowed sizes and which widgets are 'multiple'. Give each instance of a 'multiple' widget a distinct key. The payload is sanitised against the registry. |
| `update_me` | - | Update the currently authenticated user's profile (self-service). Accepts first_name, last_name, phone, language, timezone, theme_preference. |

## Incidents

| Tool | Permission | Description |
| --- | --- | --- |
| `batch_create_incident_evidences` | `incidents.evidence.create` | Create or upsert multiple incident evidences in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_incident_notifications` | `incidents.notification.create` | Create or upsert multiple incident notifications in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_incident_response_actions` | `incidents.incident.create` | Create or upsert multiple incident response actions in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_incident_response_plans` | `incidents.response_plan.create` | Create or upsert multiple incident response plans in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_incidents` | `incidents.incident.create` | Create or upsert multiple incidents in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_obligation_templates` | `incidents.response_plan.create` | Create or upsert multiple obligation templates in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_personal_data_breachs` | `incidents.notification.create` | Create or upsert multiple personal data breachs in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_post_incident_reviews` | `incidents.review.create` | Create or upsert multiple post incident reviews in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_reporting_authoritys` | `incidents.response_plan.create` | Create or upsert multiple reporting authoritys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_security_events` | `incidents.event.create` | Create or upsert multiple security events in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `create_evidence_custody_event` | `incidents.evidence.update` | Record one handling act on an evidence item. The chain of custody is append-only: there is no update and no delete tool, and a mistake is corrected by appending a further act that states what the earlier one got wrong. The actor is always the calling account and the source is always 'manual'. Do not use this to assert an integrity verdict: call verify_evidence_integrity, which measures the artefact itself. |
| `create_incident` | `incidents.incident.create` | Create a new incident |
| `create_incident_evidence` | `incidents.evidence.create` | Create a new incident evidence |
| `create_incident_notification` | `incidents.notification.create` | Create a new incident notification |
| `create_incident_response_action` | `incidents.incident.create` | Create a new incident response action |
| `create_incident_response_plan` | `incidents.response_plan.create` | Create a new incident response plan |
| `create_incident_timeline_entry` | `incidents.incident.create` | Append one entry to an incident's chronology. The chronology is append-only: there is no update and no delete tool. A mistake is corrected by appending a further entry of type 'correction' that names the entry it supersedes and states why. The author is always the calling account and the source is always 'manual'. |
| `create_notification_filing` | `incidents.notification.update` | Record that a notification obligation was actually transmitted. The filing log is append-only: there is no update and no delete tool, and an amendment is a further filing, never a rewrite. The first filing on an obligation runs through the lifecycle and freezes its lateness verdict; later filings insert without disturbing it. The submitter is always the calling account. |
| `create_obligation_template` | `incidents.response_plan.create` | Create a new obligation template |
| `create_personal_data_breach` | `incidents.notification.create` | Create a new personal data breach |
| `create_post_incident_review` | `incidents.review.create` | Create a new post incident review |
| `create_reporting_authority` | `incidents.response_plan.create` | Create a new reporting authority |
| `create_security_event` | `incidents.event.create` | Create a new security event |
| `declare_incident_from_event` | `incidents.event.validate` | Promote an assessed security event into an incident, as one atomic act. Creates the incident in draft, carries over the event's title, description, detection source, timestamps, reporter, scopes and affected assets, declares it through its lifecycle, links the event to it and moves the event to its confirmed-incident step. Requires both incidents.event.validate (via the transition) and incidents.incident.create. The event must be under assessment. Optional arguments override the values carried across. |
| `delete_incident` | `incidents.incident.delete` | Delete a incident |
| `delete_incident_evidence` | `incidents.evidence.delete` | Delete a incident evidence |
| `delete_incident_notification` | `incidents.notification.delete` | Delete a incident notification |
| `delete_incident_response_action` | `incidents.incident.delete` | Delete a incident response action |
| `delete_incident_response_plan` | `incidents.response_plan.delete` | Delete a incident response plan |
| `delete_obligation_template` | `incidents.response_plan.delete` | Delete a obligation template |
| `delete_personal_data_breach` | `incidents.notification.delete` | Delete a personal data breach |
| `delete_post_incident_review` | `incidents.review.delete` | Delete a post incident review |
| `delete_reporting_authority` | `incidents.response_plan.delete` | Delete a reporting authority |
| `delete_security_event` | `incidents.event.delete` | Delete a security event |
| `get_evidence_custody_event` | `incidents.evidence.read` | Get a evidence custody event by ID |
| `get_evidence_custody_event_history` | `incidents.evidence.read` | Return the change history of a evidence custody event. On an append-only ledger this is the tamper-detection surface: a row whose trail shows more writes than the design allows has been altered outside the supported paths. |
| `get_incident` | `incidents.incident.read` | Get a incident by ID |
| `get_incident_evidence` | `incidents.evidence.read` | Get a incident evidence by ID |
| `get_incident_evidence_history` | `incidents.evidence.read` | Return the change history of a incident evidence: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_incident_history` | `incidents.incident.read` | Return the change history of a incident: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_incident_notification` | `incidents.notification.read` | Get a incident notification by ID |
| `get_incident_notification_history` | `incidents.notification.read` | Return the change history of a incident notification: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_incident_response_action` | `incidents.incident.read` | Get a incident response action by ID |
| `get_incident_response_action_history` | `incidents.incident.read` | Return the change history of a incident response action: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_incident_response_plan` | `incidents.response_plan.read` | Get a incident response plan by ID |
| `get_incident_response_plan_history` | `incidents.response_plan.read` | Return the change history of a incident response plan: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_incident_timeline_entry` | `incidents.incident.read` | Get a incident timeline entry by ID |
| `get_incident_timeline_entry_history` | `incidents.incident.read` | Return the change history of a incident timeline entry. On an append-only ledger this is the tamper-detection surface: a row whose trail shows more writes than the design allows has been altered outside the supported paths. |
| `get_notification_filing` | `incidents.notification.read` | Get a notification filing by ID |
| `get_notification_filing_history` | `incidents.notification.read` | Return the change history of a notification filing. On an append-only ledger this is the tamper-detection surface: a row whose trail shows more writes than the design allows has been altered outside the supported paths. |
| `get_obligation_template` | `incidents.response_plan.read` | Get a obligation template by ID |
| `get_obligation_template_history` | `incidents.response_plan.read` | Return the change history of a obligation template: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_personal_data_breach` | `incidents.notification.read` | Get a personal data breach by ID |
| `get_personal_data_breach_history` | `incidents.notification.read` | Return the change history of a personal data breach: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_post_incident_review` | `incidents.review.read` | Get a post incident review by ID |
| `get_post_incident_review_history` | `incidents.review.read` | Return the change history of a post incident review: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_reporting_authority` | `incidents.response_plan.read` | Get a reporting authority by ID |
| `get_reporting_authority_history` | `incidents.response_plan.read` | Return the change history of a reporting authority: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_security_event` | `incidents.event.read` | Get a security event by ID |
| `get_security_event_history` | `incidents.event.read` | Return the change history of a security event: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `incident_allowed_transitions` | `incidents.incident.read` | List the lifecycle transitions the caller may perform on a incident from its current state. |
| `incident_evidence_allowed_transitions` | `incidents.evidence.read` | List the lifecycle transitions the caller may perform on a incident evidence from its current state. |
| `incident_notification_allowed_transitions` | `incidents.notification.read` | List the lifecycle transitions the caller may perform on a incident notification from its current state. |
| `incident_response_plan_allowed_transitions` | `incidents.response_plan.read` | List the lifecycle transitions the caller may perform on a incident response plan from its current state. |
| `list_evidence_custody_events` | `incidents.evidence.read` | List evidence custody events with optional search and filters. Append-only ledger: there is no update or delete tool for it. |
| `list_incident_evidences` | `incidents.evidence.read` | List incident evidences with optional search and filters |
| `list_incident_notifications` | `incidents.notification.read` | List incident notifications with optional search and filters |
| `list_incident_response_actions` | `incidents.incident.read` | List incident response actions with optional search and filters |
| `list_incident_response_plans` | `incidents.response_plan.read` | List incident response plans with optional search and filters |
| `list_incident_timeline_entries` | `incidents.incident.read` | List incident timeline entrys with optional search and filters. Append-only ledger: there is no update or delete tool for it. |
| `list_incidents` | `incidents.incident.read` | List incidents with optional search and filters |
| `list_notification_filings` | `incidents.notification.read` | List notification filings with optional search and filters. Append-only ledger: there is no update or delete tool for it. |
| `list_obligation_templates` | `incidents.response_plan.read` | List obligation templates with optional search and filters |
| `list_overdue_incident_notifications` | `incidents.notification.read` | List every notification obligation whose statutory deadline has passed with no filing recorded: the 'are we late' question answered in one call. Returns the obligation, its regime and recipient, the deadline, how many hours it is overdue, and the incident it belongs to with its manager. Obligations with no deadline, already filed, or in a terminal step are excluded. |
| `list_personal_data_breachs` | `incidents.notification.read` | List personal data breachs with optional search and filters |
| `list_post_incident_reviews` | `incidents.review.read` | List post incident reviews with optional search and filters |
| `list_reporting_authoritys` | `incidents.response_plan.read` | List reporting authoritys with optional search and filters |
| `list_security_events` | `incidents.event.read` | List security events with optional search and filters |
| `obligation_template_allowed_transitions` | `incidents.response_plan.read` | List the lifecycle transitions the caller may perform on a obligation template from its current state. |
| `personal_data_breach_allowed_transitions` | `incidents.notification.read` | List the lifecycle transitions the caller may perform on a personal data breach from its current state. |
| `post_incident_review_allowed_transitions` | `incidents.review.read` | List the lifecycle transitions the caller may perform on a post incident review from its current state. |
| `reporting_authority_allowed_transitions` | `incidents.response_plan.read` | List the lifecycle transitions the caller may perform on a reporting authority from its current state. |
| `security_event_allowed_transitions` | `incidents.event.read` | List the lifecycle transitions the caller may perform on a security event from its current state. |
| `transition_incident` | `incidents.incident.read` | Change the lifecycle state of a incident (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_incident_evidence` | `incidents.evidence.read` | Change the lifecycle state of a incident evidence (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_incident_notification` | `incidents.notification.read` | Change the lifecycle state of a incident notification (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_incident_response_plan` | `incidents.response_plan.read` | Change the lifecycle state of a incident response plan (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_obligation_template` | `incidents.response_plan.read` | Change the lifecycle state of a obligation template (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_personal_data_breach` | `incidents.notification.read` | Change the lifecycle state of a personal data breach (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_post_incident_review` | `incidents.review.read` | Change the lifecycle state of a post incident review (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_reporting_authority` | `incidents.response_plan.read` | Change the lifecycle state of a reporting authority (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_security_event` | `incidents.event.read` | Change the lifecycle state of a security event (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `update_incident` | `incidents.incident.update` | Update an existing incident |
| `update_incident_evidence` | `incidents.evidence.update` | Update an existing incident evidence |
| `update_incident_notification` | `incidents.notification.update` | Update an existing incident notification |
| `update_incident_response_action` | `incidents.incident.update` | Update an existing incident response action |
| `update_incident_response_plan` | `incidents.response_plan.update` | Update an existing incident response plan |
| `update_obligation_template` | `incidents.response_plan.update` | Update an existing obligation template |
| `update_personal_data_breach` | `incidents.notification.update` | Update an existing personal data breach |
| `update_post_incident_review` | `incidents.review.update` | Update an existing post incident review |
| `update_reporting_authority` | `incidents.response_plan.update` | Update an existing reporting authority |
| `update_security_event` | `incidents.event.update` | Update an existing security event |
| `verify_evidence_integrity` | `incidents.evidence.update` | Re-measure an evidence artefact and append the result to its chain of custody. Returns one of three outcomes, which are never collapsed into each other: 'match' (the artefact was read and its digest equals the recorded content hash), 'mismatch' (it was read and the digest differs, which is a permanent chain-of-custody break) and 'not_verifiable' (the item is registered by reference, or the file is missing or unreadable, which is a claim about the storage and not about the artefact). The digest is measured, never asserted by the caller. |

## Reports and management review

| Tool | Permission | Description |
| --- | --- | --- |
| `create_isms_change` | `reports.management_review.update` | Record an ISMS change decided during a management review. |
| `create_management_review` | `reports.management_review.create` | Create a management review (ISO 27001:2022 clause 9.3). |
| `create_management_review_decision` | `reports.management_review.update` | Record a decision from a management review (ISO 27001:2022 clause 9.3.3). |
| `delete_report` | `reports.report.delete` | Delete a generated report |
| `download_report` | `reports.report.read` | Retrieve the binary content of a previously generated report. Returns the file as a base64-encoded string along with its content type, size and original filename. Use list_reports first to discover available report IDs. |
| `export_management_review` | `reports.management_review.read` | Export a management review as DOCX (meeting minutes) or PPTX (presentation). Returns base64-encoded content. |
| `generate_audit_report` | `reports.report.create` | Generate an audit report PDF for a completed or closed compliance assessment |
| `generate_management_review_docx` | `reports.report.create` | Generate a management review meeting minutes document (Word) covering ISO 27001 clause 9.3 inputs: action plans, issues, stakeholders, security performance, risks, and improvement opportunities |
| `generate_management_review_pptx` | `reports.report.create` | Generate a management review presentation (PowerPoint) covering ISO 27001 clause 9.3 inputs: action plans, issues, stakeholders, security performance, risks, and improvement opportunities |
| `generate_soa_report` | `reports.report.create` | Generate a Statement of Applicability (SoA) PDF report for one or more frameworks |
| `get_management_review` | `reports.management_review.read` | Get a management review by ID, with "completeness" : what its closure waits for (an owner and a due date on every decision) and what is advised (the approver, the agenda, the participants, the next review date, the executive summary once held). |
| `get_management_review_decision` | `reports.management_review.read` | Get a decision of a management review (ISO 27001:2022 clause 9.3.3) by ID, with "completeness" : what it still needs (an owner and a due date, which the closure of its review waits for) and what is advised (the rationale; the implementation date and evidence once implemented). |
| `list_isms_changes` | `reports.management_review.read` | List ISMS changes decided during management reviews (ISO 27001:2022 clause 9.3.3), with affected_document_ids : the governed documents (documents.Policy) each change requires to revise. |
| `list_management_review_decisions` | `reports.management_review.read` | List decisions (ISO 27001:2022 clause 9.3.3 outputs). Filter by review or status. |
| `list_management_reviews` | `reports.management_review.read` | List management reviews (ISO 27001:2022 clause 9.3). Filter by status or scope. |
| `list_reports` | `reports.report.read` | List generated reports, optionally filtered by report_type |
| `promote_decision_to_action_plan` | `reports.management_review.update` | Create a ComplianceActionPlan from a management review decision. |
| `set_participant_signature` | `reports.management_review.update` | Attach a graphical signature (data URI) to a participant for DOCX embedding. |
| `transition_management_review` | `reports.management_review.update` | Transition a management review to a new status (planned -> in_preparation -> held -> closed, or cancelled). |

## Risks

| Tool | Permission | Description |
| --- | --- | --- |
| `batch_create_ebios_attack_path_steps` | `risks.ebios_strategic.create` | Create or upsert multiple ebios attack path steps in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_attack_techniques` | `risks.ebios_operational.create` | Create or upsert multiple ebios attack techniques in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_baseline_gaps` | `risks.ebios_baseline.create` | Create or upsert multiple ebios baseline gaps in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_ecosystem_stakeholders` | `risks.ebios_ecosystem.create` | Create or upsert multiple ebios ecosystem stakeholders in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_feared_events` | `risks.ebios_baseline.create` | Create or upsert multiple ebios feared events in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_operational_scenarios` | `risks.ebios_operational.create` | Create or upsert multiple ebios operational scenarios in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_pacs_measures` | `risks.ebios_summary.create` | Create or upsert multiple ebios pacs measures in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_risk_sources` | `risks.ebios_risk_source.create` | Create or upsert multiple ebios risk sources in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_security_baselines` | `risks.ebios_baseline.create` | Create or upsert multiple ebios security baselines in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_sr_ov_pairs` | `risks.ebios_risk_source.create` | Create or upsert multiple ebios sr ov pairs in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_strategic_scenarios` | `risks.ebios_strategic.create` | Create or upsert multiple ebios strategic scenarios in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_study_frameworks` | `risks.ebios_assessment.create` | Create or upsert multiple ebios study frameworks in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_summarys` | `risks.ebios_summary.create` | Create or upsert multiple ebios summarys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_targeted_objectives` | `risks.ebios_risk_source.create` | Create or upsert multiple ebios targeted objectives in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_ebios_workshops` | `risks.ebios_assessment.create` | Create or upsert multiple ebios workshops in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_iso27005_risks` | `risks.iso27005.create` | Create or upsert multiple iso27005 risks in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_risk_acceptances` | `risks.acceptance.create` | Create or upsert multiple risk acceptances in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_risk_assessments` | `risks.assessment.create` | Create or upsert multiple risk assessments in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_risk_criterias` | `risks.criteria.create` | Create or upsert multiple risk criterias in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_risk_levels` | `risks.criteria.create` | Create or upsert multiple risk levels in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_risk_treatment_plans` | `risks.treatment.create` | Create or upsert multiple risk treatment plans in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_risks` | `risks.risk.create` | Create or upsert multiple risks in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_scale_levels` | `risks.criteria.create` | Create or upsert multiple scale levels in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_threats` | `risks.threat.create` | Create or upsert multiple threats in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_treatment_actions` | `risks.treatment.create` | Create or upsert multiple treatment actions in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_vulnerabilitys` | `risks.vulnerability.create` | Create or upsert multiple vulnerabilitys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `capture_ebios_risk_mappings` | `risks.ebios_summary.update` | Snapshot the assessment's risk register into the EbiosSummary before / after JSON slots so the cartography can render the treatment effect. Pass capture_before / capture_after to scope the update; both default to true. |
| `consolidate_ebios_operational_scenario_to_risk` | `risks.risk.create` | Materialise an EBIOS operational scenario into a Risk in the unified register. Idempotent: returns the existing Risk if the scenario has already been consolidated. |
| `consolidate_iso27005_risk` | `risks.risk.create` | Materialise an ISO 27005 analysis (threat × vulnerability) into a Risk in the unified register. Idempotent: returns the existing Risk if the analysis has already been consolidated. The source link is preserved via source_entity_id / source_entity_type on the resulting Risk. |
| `create_ebios_attack_path_step` | `risks.ebios_strategic.create` | Create a new ebios attack path step |
| `create_ebios_attack_technique` | `risks.ebios_operational.create` | Create a new ebios attack technique |
| `create_ebios_baseline_gap` | `risks.ebios_baseline.create` | Create a new ebios baseline gap |
| `create_ebios_ecosystem_stakeholder` | `risks.ebios_ecosystem.create` | Create a new ebios ecosystem stakeholder |
| `create_ebios_feared_event` | `risks.ebios_baseline.create` | Create a new ebios feared event |
| `create_ebios_operational_scenario` | `risks.ebios_operational.create` | Create a new ebios operational scenario |
| `create_ebios_pacs_measure` | `risks.ebios_summary.create` | Create a new ebios pacs measure |
| `create_ebios_risk_source` | `risks.ebios_risk_source.create` | Create a new ebios risk source |
| `create_ebios_security_baseline` | `risks.ebios_baseline.create` | Create a new ebios security baseline |
| `create_ebios_sr_ov_pair` | `risks.ebios_risk_source.create` | Create a new ebios sr ov pair |
| `create_ebios_strategic_scenario` | `risks.ebios_strategic.create` | Create a new ebios strategic scenario |
| `create_ebios_study_framework` | `risks.ebios_assessment.create` | Create a new ebios study framework |
| `create_ebios_summary` | `risks.ebios_summary.create` | Create a new ebios summary |
| `create_ebios_targeted_objective` | `risks.ebios_risk_source.create` | Create a new ebios targeted objective |
| `create_ebios_workshop` | `risks.ebios_assessment.create` | Create a new ebios workshop |
| `create_iso27005_risk` | `risks.iso27005.create` | Create a new iso27005 risk |
| `create_risk` | `risks.risk.create` | Create a new risk |
| `create_risk_acceptance` | `risks.acceptance.create` | Create a new risk acceptance |
| `create_risk_assessment` | `risks.assessment.create` | Create a new risk assessment |
| `create_risk_criteria` | `risks.criteria.create` | Create a new risk criteria |
| `create_risk_level` | `risks.criteria.create` | Create a new risk level |
| `create_risk_treatment_plan` | `risks.treatment.create` | Create a new risk treatment plan |
| `create_scale_level` | `risks.criteria.create` | Create a new scale level |
| `create_threat` | `risks.threat.create` | Create a new threat |
| `create_treatment_action` | `risks.treatment.create` | Create a new treatment action |
| `create_vulnerability` | `risks.vulnerability.create` | Create a new vulnerability |
| `delete_ebios_attack_path_step` | `risks.ebios_strategic.delete` | Delete a ebios attack path step |
| `delete_ebios_attack_technique` | `risks.ebios_operational.delete` | Delete a ebios attack technique |
| `delete_ebios_baseline_gap` | `risks.ebios_baseline.delete` | Delete a ebios baseline gap |
| `delete_ebios_ecosystem_stakeholder` | `risks.ebios_ecosystem.delete` | Delete a ebios ecosystem stakeholder |
| `delete_ebios_feared_event` | `risks.ebios_baseline.delete` | Delete a ebios feared event |
| `delete_ebios_operational_scenario` | `risks.ebios_operational.delete` | Delete a ebios operational scenario |
| `delete_ebios_pacs_measure` | `risks.ebios_summary.delete` | Delete a ebios pacs measure |
| `delete_ebios_risk_source` | `risks.ebios_risk_source.delete` | Delete a ebios risk source |
| `delete_ebios_security_baseline` | `risks.ebios_baseline.delete` | Delete a ebios security baseline |
| `delete_ebios_sr_ov_pair` | `risks.ebios_risk_source.delete` | Delete a ebios sr ov pair |
| `delete_ebios_strategic_scenario` | `risks.ebios_strategic.delete` | Delete a ebios strategic scenario |
| `delete_ebios_study_framework` | `risks.ebios_assessment.delete` | Delete a ebios study framework |
| `delete_ebios_summary` | `risks.ebios_summary.delete` | Delete a ebios summary |
| `delete_ebios_targeted_objective` | `risks.ebios_risk_source.delete` | Delete a ebios targeted objective |
| `delete_ebios_workshop` | `risks.ebios_assessment.delete` | Delete a ebios workshop |
| `delete_iso27005_risk` | `risks.iso27005.delete` | Delete a iso27005 risk |
| `delete_risk` | `risks.risk.delete` | Delete a risk |
| `delete_risk_acceptance` | `risks.acceptance.delete` | Delete a risk acceptance |
| `delete_risk_assessment` | `risks.assessment.delete` | Delete a risk assessment |
| `delete_risk_criteria` | `risks.criteria.delete` | Delete a risk criteria |
| `delete_risk_level` | `risks.criteria.delete` | Delete a risk level |
| `delete_risk_treatment_plan` | `risks.treatment.delete` | Delete a risk treatment plan |
| `delete_scale_level` | `risks.criteria.delete` | Delete a scale level |
| `delete_threat` | `risks.threat.delete` | Delete a threat |
| `delete_treatment_action` | `risks.treatment.delete` | Delete a treatment action |
| `delete_vulnerability` | `risks.vulnerability.delete` | Delete a vulnerability |
| `ebios_ecosystem_stakeholder_allowed_transitions` | `risks.ebios_ecosystem.read` | List the lifecycle transitions the caller may perform on a ebios ecosystem stakeholder from its current state. |
| `ebios_operational_scenario_allowed_transitions` | `risks.ebios_operational.read` | List the lifecycle transitions the caller may perform on a ebios operational scenario from its current state. |
| `ebios_risk_source_allowed_transitions` | `risks.ebios_risk_source.read` | List the lifecycle transitions the caller may perform on a ebios risk source from its current state. |
| `ebios_security_baseline_allowed_transitions` | `risks.ebios_baseline.read` | List the lifecycle transitions the caller may perform on a ebios security baseline from its current state. |
| `ebios_sr_ov_pair_allowed_transitions` | `risks.ebios_risk_source.read` | List the lifecycle transitions the caller may perform on a ebios sr ov pair from its current state. |
| `ebios_strategic_scenario_allowed_transitions` | `risks.ebios_strategic.read` | List the lifecycle transitions the caller may perform on a ebios strategic scenario from its current state. |
| `ebios_summary_allowed_transitions` | `risks.ebios_summary.read` | List the lifecycle transitions the caller may perform on a ebios summary from its current state. |
| `generate_iso27005_report` | `risks.export.read` | Generate an ISO 27005 risk assessment DOCX report for a single assessment. The report covers context, criteria, threats, vulnerabilities, analyses, consolidated risks, treatment plans and acceptances. Persisted as a Report. |
| `generate_risk_register` | `risks.export.read` | Generate an Excel (.xlsx) export of the risk register. Optional filters: scope_ids, assessment_id, status, priority. When omitted, scope filtering falls back to the user's allowed scopes. The generated file is persisted as a Report. |
| `get_ebios_attack_path_step` | `risks.ebios_strategic.read` | Get a ebios attack path step by ID |
| `get_ebios_attack_path_step_history` | `risks.ebios_strategic.read` | Return the change history of a ebios attack path step: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_attack_technique` | `risks.ebios_operational.read` | Get a ebios attack technique by ID |
| `get_ebios_attack_technique_history` | `risks.ebios_operational.read` | Return the change history of a ebios attack technique: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_baseline_gap` | `risks.ebios_baseline.read` | Get a ebios baseline gap by ID |
| `get_ebios_baseline_gap_history` | `risks.ebios_baseline.read` | Return the change history of a ebios baseline gap: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_ecosystem_stakeholder` | `risks.ebios_ecosystem.read` | Get a ebios ecosystem stakeholder by ID |
| `get_ebios_ecosystem_stakeholder_history` | `risks.ebios_ecosystem.read` | Return the change history of a ebios ecosystem stakeholder: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_feared_event` | `risks.ebios_baseline.read` | Get a ebios feared event by ID |
| `get_ebios_feared_event_history` | `risks.ebios_baseline.read` | Return the change history of a ebios feared event: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_operational_scenario` | `risks.ebios_operational.read` | Get a ebios operational scenario by ID |
| `get_ebios_operational_scenario_history` | `risks.ebios_operational.read` | Return the change history of a ebios operational scenario: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_pacs_measure` | `risks.ebios_summary.read` | Get a ebios pacs measure by ID |
| `get_ebios_pacs_measure_history` | `risks.ebios_summary.read` | Return the change history of a ebios pacs measure: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_risk_source` | `risks.ebios_risk_source.read` | Get a ebios risk source by ID |
| `get_ebios_risk_source_history` | `risks.ebios_risk_source.read` | Return the change history of a ebios risk source: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_security_baseline` | `risks.ebios_baseline.read` | Get a ebios security baseline by ID |
| `get_ebios_security_baseline_history` | `risks.ebios_baseline.read` | Return the change history of a ebios security baseline: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_sr_ov_pair` | `risks.ebios_risk_source.read` | Get a ebios sr ov pair by ID |
| `get_ebios_sr_ov_pair_history` | `risks.ebios_risk_source.read` | Return the change history of a ebios sr ov pair: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_strategic_scenario` | `risks.ebios_strategic.read` | Get a ebios strategic scenario by ID |
| `get_ebios_strategic_scenario_history` | `risks.ebios_strategic.read` | Return the change history of a ebios strategic scenario: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_study_framework` | `risks.ebios_assessment.read` | Get a ebios study framework by ID |
| `get_ebios_study_framework_history` | `risks.ebios_assessment.read` | Return the change history of a ebios study framework: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_summary` | `risks.ebios_summary.read` | Get a ebios summary by ID |
| `get_ebios_summary_history` | `risks.ebios_summary.read` | Return the change history of a ebios summary: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_targeted_objective` | `risks.ebios_risk_source.read` | Get a ebios targeted objective by ID |
| `get_ebios_targeted_objective_history` | `risks.ebios_risk_source.read` | Return the change history of a ebios targeted objective: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_ebios_workshop` | `risks.ebios_assessment.read` | Get a ebios workshop by ID |
| `get_ebios_workshop_history` | `risks.ebios_assessment.read` | Return the change history of a ebios workshop: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_iso27005_risk` | `risks.iso27005.read` | Get a iso27005 risk by ID |
| `get_iso27005_risk_history` | `risks.iso27005.read` | Return the change history of a iso27005 risk: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_mitre_attack_technique` | `risks.ebios_operational.read` | Get a MITRE ATT&CK technique by ID. |
| `get_risk` | `risks.risk.read` | Get a risk by ID |
| `get_risk_acceptance` | `risks.acceptance.read` | Get a risk acceptance by ID |
| `get_risk_acceptance_history` | `risks.acceptance.read` | Return the change history of a risk acceptance: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_risk_assessment` | `risks.assessment.read` | Get a risk assessment by ID |
| `get_risk_assessment_history` | `risks.assessment.read` | Return the change history of a risk assessment: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_risk_criteria` | `risks.criteria.read` | Get a risk criteria by ID |
| `get_risk_criteria_history` | `risks.criteria.read` | Return the change history of a risk criteria: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_risk_heatmap` | `risks.risk.read` | Count the risks within your scopes on the likelihood x impact grid (the risk heat map), for one risk assessment or all of them, at the initial, current (default) or residual stage. Each cell lists up to five of its risks and carries the risk level Cairn computed from the risk criteria (the most severe of the cell), named and coloured by those criteria in `levels`; risks rated under several criteria are counted without a level. Risks not yet rated at that stage are counted apart. Hosts that support MCP Apps show it as a grid. |
| `get_risk_history` | `risks.risk.read` | Return the change history of a risk: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_risk_level` | `risks.criteria.read` | Get a risk level by ID |
| `get_risk_treatment_plan` | `risks.treatment.read` | Get a risk treatment plan by ID |
| `get_risk_treatment_plan_history` | `risks.treatment.read` | Return the change history of a risk treatment plan: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_scale_level` | `risks.criteria.read` | Get a scale level by ID |
| `get_threat` | `risks.threat.read` | Get a threat by ID |
| `get_threat_history` | `risks.threat.read` | Return the change history of a threat: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_treatment_action` | `risks.treatment.read` | Get a treatment action by ID |
| `get_vulnerability` | `risks.vulnerability.read` | Get a vulnerability by ID |
| `get_vulnerability_history` | `risks.vulnerability.read` | Return the change history of a vulnerability: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `iso27005_risk_allowed_transitions` | `risks.iso27005.read` | List the lifecycle transitions the caller may perform on a iso27005 risk from its current state. |
| `link_risk_requirements` | `risks.risk.update` | Link one or more compliance requirements to a risk. This is additive - existing links are preserved. Provide a risk_id and a list of requirement_ids to attach. |
| `link_treatment_plan_action_plans` | `risks.treatment.update` | Link one or more compliance action plans to a risk treatment plan. This is additive - existing links are preserved. Provide a treatment_plan_id and a list of action_plan_ids to attach. |
| `list_ebios_attack_path_steps` | `risks.ebios_strategic.read` | List ebios attack path steps with optional search and filters |
| `list_ebios_attack_techniques` | `risks.ebios_operational.read` | List ebios attack techniques with optional search and filters |
| `list_ebios_baseline_gaps` | `risks.ebios_baseline.read` | List ebios baseline gaps with optional search and filters |
| `list_ebios_ecosystem_stakeholders` | `risks.ebios_ecosystem.read` | List ebios ecosystem stakeholders with optional search and filters |
| `list_ebios_feared_events` | `risks.ebios_baseline.read` | List ebios feared events with optional search and filters |
| `list_ebios_operational_scenarios` | `risks.ebios_operational.read` | List ebios operational scenarios with optional search and filters |
| `list_ebios_pacs_measures` | `risks.ebios_summary.read` | List ebios pacs measures with optional search and filters |
| `list_ebios_risk_sources` | `risks.ebios_risk_source.read` | List ebios risk sources with optional search and filters |
| `list_ebios_security_baselines` | `risks.ebios_baseline.read` | List ebios security baselines with optional search and filters |
| `list_ebios_sr_ov_pairs` | `risks.ebios_risk_source.read` | List ebios sr ov pairs with optional search and filters |
| `list_ebios_strategic_scenarios` | `risks.ebios_strategic.read` | List ebios strategic scenarios with optional search and filters |
| `list_ebios_study_frameworks` | `risks.ebios_assessment.read` | List ebios study frameworks with optional search and filters |
| `list_ebios_summarys` | `risks.ebios_summary.read` | List ebios summarys with optional search and filters |
| `list_ebios_targeted_objectives` | `risks.ebios_risk_source.read` | List ebios targeted objectives with optional search and filters |
| `list_ebios_workshops` | `risks.ebios_assessment.read` | List ebios workshops with optional search and filters |
| `list_iso27005_risks` | `risks.iso27005.read` | List iso27005 risks with optional search and filters |
| `list_mitre_attack_techniques` | `risks.ebios_operational.read` | List MITRE ATT&CK techniques (Enterprise Matrix). Filterable by tactic, mitre_id and active flag. |
| `list_risk_acceptances` | `risks.acceptance.read` | List risk acceptances with optional search and filters |
| `list_risk_assessments` | `risks.assessment.read` | List risk assessments with optional search and filters |
| `list_risk_criterias` | `risks.criteria.read` | List risk criterias with optional search and filters |
| `list_risk_levels` | `risks.criteria.read` | List risk levels with optional search and filters |
| `list_risk_requirements` | `risks.risk.read` | List all compliance requirements linked to a risk. Returns requirement id, reference, number, name, compliance_status and framework_id for each linked requirement. |
| `list_risk_treatment_plans` | `risks.treatment.read` | List risk treatment plans with optional search and filters |
| `list_risks` | `risks.risk.read` | List risks with optional search and filters |
| `list_scale_levels` | `risks.criteria.read` | List scale levels with optional search and filters |
| `list_threats` | `risks.threat.read` | List threats with optional search and filters |
| `list_treatment_actions` | `risks.treatment.read` | List treatment actions with optional search and filters |
| `list_treatment_plan_action_plans` | `risks.treatment.read` | List all compliance action plans linked to a risk treatment plan. Returns action plan id, reference, name, status, priority, progress_percentage and owner_id for each link. |
| `list_vulnerabilitys` | `risks.vulnerability.read` | List vulnerabilitys with optional search and filters |
| `risk_acceptance_allowed_transitions` | `risks.acceptance.read` | List the lifecycle transitions the caller may perform on a risk acceptance from its current state. |
| `risk_allowed_transitions` | `risks.risk.read` | List the lifecycle transitions the caller may perform on a risk from its current state. |
| `risk_assessment_allowed_transitions` | `risks.assessment.read` | List the lifecycle transitions the caller may perform on a risk assessment from its current state. |
| `risk_treatment_plan_allowed_transitions` | `risks.treatment.read` | List the lifecycle transitions the caller may perform on a risk treatment plan from its current state. |
| `set_risk_requirements` | `risks.risk.update` | Replace the full set of linked requirements on a risk. All previous links are removed and replaced by the supplied list. Pass an empty requirement_ids list to clear all links. |
| `set_treatment_plan_action_plans` | `risks.treatment.update` | Replace the full set of compliance action plans linked to a risk treatment plan. All previous links are removed and replaced by the supplied list. Pass an empty action_plan_ids list to clear all links. |
| `threat_allowed_transitions` | `risks.threat.read` | List the lifecycle transitions the caller may perform on a threat from its current state. |
| `transition_ebios_ecosystem_stakeholder` | `risks.ebios_ecosystem.read` | Change the lifecycle state of a ebios ecosystem stakeholder (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_ebios_operational_scenario` | `risks.ebios_operational.read` | Change the lifecycle state of a ebios operational scenario (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_ebios_risk_source` | `risks.ebios_risk_source.read` | Change the lifecycle state of a ebios risk source (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_ebios_security_baseline` | `risks.ebios_baseline.read` | Change the lifecycle state of a ebios security baseline (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_ebios_sr_ov_pair` | `risks.ebios_risk_source.read` | Change the lifecycle state of a ebios sr ov pair (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_ebios_strategic_scenario` | `risks.ebios_strategic.read` | Change the lifecycle state of a ebios strategic scenario (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_ebios_summary` | `risks.ebios_summary.read` | Change the lifecycle state of a ebios summary (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_iso27005_risk` | `risks.iso27005.read` | Change the lifecycle state of a iso27005 risk (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_risk` | `risks.risk.read` | Change the lifecycle state of a risk (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_risk_acceptance` | `risks.acceptance.read` | Change the lifecycle state of a risk acceptance (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_risk_assessment` | `risks.assessment.read` | Change the lifecycle state of a risk assessment (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_risk_treatment_plan` | `risks.treatment.read` | Change the lifecycle state of a risk treatment plan (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_threat` | `risks.threat.read` | Change the lifecycle state of a threat (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_vulnerability` | `risks.vulnerability.read` | Change the lifecycle state of a vulnerability (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `unlink_risk_requirements` | `risks.risk.update` | Remove one or more compliance requirements from a risk. Only the specified links are removed; other links are preserved. Provide a risk_id and a list of requirement_ids to detach. |
| `unlink_treatment_plan_action_plans` | `risks.treatment.update` | Remove one or more compliance action plans from a risk treatment plan. Only the specified links are removed; other links are preserved. |
| `update_ebios_attack_path_step` | `risks.ebios_strategic.update` | Update an existing ebios attack path step |
| `update_ebios_attack_technique` | `risks.ebios_operational.update` | Update an existing ebios attack technique |
| `update_ebios_baseline_gap` | `risks.ebios_baseline.update` | Update an existing ebios baseline gap |
| `update_ebios_ecosystem_stakeholder` | `risks.ebios_ecosystem.update` | Update an existing ebios ecosystem stakeholder |
| `update_ebios_feared_event` | `risks.ebios_baseline.update` | Update an existing ebios feared event |
| `update_ebios_operational_scenario` | `risks.ebios_operational.update` | Update an existing ebios operational scenario |
| `update_ebios_pacs_measure` | `risks.ebios_summary.update` | Update an existing ebios pacs measure |
| `update_ebios_risk_source` | `risks.ebios_risk_source.update` | Update an existing ebios risk source |
| `update_ebios_security_baseline` | `risks.ebios_baseline.update` | Update an existing ebios security baseline |
| `update_ebios_sr_ov_pair` | `risks.ebios_risk_source.update` | Update an existing ebios sr ov pair |
| `update_ebios_strategic_scenario` | `risks.ebios_strategic.update` | Update an existing ebios strategic scenario |
| `update_ebios_study_framework` | `risks.ebios_assessment.update` | Update an existing ebios study framework |
| `update_ebios_summary` | `risks.ebios_summary.update` | Update an existing ebios summary |
| `update_ebios_targeted_objective` | `risks.ebios_risk_source.update` | Update an existing ebios targeted objective |
| `update_ebios_workshop` | `risks.ebios_assessment.update` | Update an existing ebios workshop |
| `update_iso27005_risk` | `risks.iso27005.update` | Update an existing iso27005 risk |
| `update_risk` | `risks.risk.update` | Update an existing risk |
| `update_risk_acceptance` | `risks.acceptance.update` | Update an existing risk acceptance |
| `update_risk_assessment` | `risks.assessment.update` | Update an existing risk assessment |
| `update_risk_criteria` | `risks.criteria.update` | Update an existing risk criteria |
| `update_risk_level` | `risks.criteria.update` | Update an existing risk level |
| `update_risk_treatment_plan` | `risks.treatment.update` | Update an existing risk treatment plan |
| `update_scale_level` | `risks.criteria.update` | Update an existing scale level |
| `update_threat` | `risks.threat.update` | Update an existing threat |
| `update_treatment_action` | `risks.treatment.update` | Update an existing treatment action |
| `update_vulnerability` | `risks.vulnerability.update` | Update an existing vulnerability |
| `vulnerability_allowed_transitions` | `risks.vulnerability.read` | List the lifecycle transitions the caller may perform on a vulnerability from its current state. |

## System and administration

| Tool | Permission | Description |
| --- | --- | --- |
| `batch_create_mcp_skills` | `system.mcp_skill.create` | Create or upsert multiple mcp skills in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `create_mcp_skill` | `system.mcp_skill.create` | Create a new mcp skill |
| `create_user` | `system.users.create` | Provision a new user via the invitation flow so it can be referenced as an owner / reviewer. No password is accepted: the account is created with an unusable password and the response returns an 'activation_url' the invitee follows to set their first credential. 'groups' are role / group names that must already exist (use list_groups). Requires the system.users.create permission. |
| `create_webhook` | `system.webhooks.create` | Create a webhook for the caller : Cairn POSTs a signed event to its address on every creation, update, deletion or lifecycle transition of a record the caller may read, in the chosen modules. Answers the secret once : the receiver checks the Cairn-Signature header (t=<timestamp>,v1=<HMAC-SHA256 of '<timestamp>.<body>'>) with it. Nothing is sent while the operator has not turned webhooks on. |
| `delete_mcp_skill` | `system.mcp_skill.delete` | Delete a mcp skill |
| `delete_webhook` | `system.webhooks.delete` | Delete one of the caller's webhooks and its deliveries. |
| `get_company_settings` | `system.config.read` | Get the company settings (name, application name, AI assistant name, address, accent colour, whether the company logo replaces the Cairn logo) |
| `get_group` | `system.groups.read` | Get group details including permissions and the identity provider groups mapped to it |
| `get_mcp_skill` | `system.mcp_skill.read` | Get a mcp skill by ID |
| `get_mcp_skill_history` | `system.mcp_skill.read` | Return the change history of a mcp skill: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_single_sign_on` | `system.config.read` | Describe single sign-on on this instance : for OpenID Connect and SAML 2.0, whether it is on, the identity provider named by the settings and the addresses to register there (redirect address, entity ID, assertion consumer service, metadata; absolute when SITE_URL is set), and whether a first sign-in creates an account or links the existing one with the same email. Read only : single sign-on is configured by the settings of the instance. Never returns the client secret. Requires system.config.read. |
| `get_user` | `system.users.read` | Get detailed information about a user |
| `get_webhook` | `system.webhooks.read` | Read one of the caller's webhooks by id. |
| `list_access_logs` | `system.audit_trail.read` | List access logs (authentication events) |
| `list_assistant_feedback` | `system.assistant_feedback.read` | List user feedback on Ask Cairn answers (thumbs up/down and optional comment), with the original question, language and the LLM response. Read-only; for quality analysis. Feedback already marked corrected is excluded unless include_resolved=true. |
| `list_groups` | `system.groups.read` | List all groups |
| `list_mcp_skills` | `system.mcp_skill.read` | List mcp skills with optional search and filters |
| `list_permissions` | `system.groups.read` | List all available permissions |
| `list_users` | `system.users.read` | List users with optional search |
| `list_webhook_deliveries` | `system.webhooks.read` | List the deliveries of one of the caller's webhooks, newest first : event, payload, status (pending, delivered, failed), attempts, last response code and error. |
| `list_webhook_events` | `system.webhooks.read` | List every event a webhook may receive, named <module>.<entity>.<action> (e.g. context.issue.updated). |
| `list_webhooks` | `system.webhooks.read` | List the caller's webhooks (every webhook for a superuser) : name, address, modules, events, active. The secret is never listed, only its last four characters. |
| `mcp_skill_allowed_transitions` | `system.mcp_skill.read` | List the lifecycle transitions the caller may perform on a mcp skill from its current state. |
| `rotate_webhook_secret` | `system.webhooks.update` | Give one of the caller's webhooks a new secret and answer it, this once. The previous secret no longer signs anything : the receiver must be given the new one. |
| `set_group_identity_provider_groups` | `system.groups.update` | Set the values of the identity provider's groups claim that make a person a member of this group. At each single sign-on, the person joins the group when one of them is among their groups, and leaves it otherwise; an empty list returns the group to members managed by hand. Values are compared exactly (case included). Requires system.groups.update. |
| `test_webhook` | `system.webhooks.update` | Send the ping event to one of the caller's webhooks now, once, and answer how the attempt went (status, response code, error). |
| `transition_mcp_skill` | `system.mcp_skill.read` | Change the lifecycle state of a mcp skill (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `update_company_settings` | `system.config.update` | Update company settings (name, application name, AI assistant name, address, accent colour, and/or whether the company logo replaces the Cairn logo) |
| `update_mcp_skill` | `system.mcp_skill.update` | Update an existing mcp skill |
| `update_webhook` | `system.webhooks.update` | Change one of the caller's webhooks : its name, address, modules, events, or turn it off (its pending deliveries are then cancelled). |

## Training and awareness

| Tool | Permission | Description |
| --- | --- | --- |
| `add_training_campaign_newcomers` | `training.campaign.update` | Re-resolve the audience of a running training campaign (RG-TRN-05): creates an enrolment, and sends the request, for every user, group member or role assignee who has none yet. Existing enrolments are never touched. Recorded in the campaign history. |
| `batch_create_competencys` | `training.competency.create` | Create or upsert multiple competencys in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_training_campaigns` | `training.campaign.create` | Create or upsert multiple training campaigns in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_training_courses` | `training.course.create` | Create or upsert multiple training courses in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `competency_allowed_transitions` | `training.competency.read` | List the lifecycle transitions the caller may perform on a competency from its current state. |
| `create_competency` | `training.competency.create` | Create a new competency |
| `create_training_campaign` | `training.campaign.create` | Create a draft training campaign asking an audience (users, groups, roles) to complete one course by a due date. Nothing is sent until the campaign is launched with transition_training_campaign(target_state='running'), which requires an active course, an audience and a due date not yet past, and resolves the audience once into one enrolment per active person; get_training_campaign lists what is still missing ('completeness'). |
| `create_training_course` | `training.course.create` | Create a new training course |
| `delete_competency` | `training.competency.delete` | Delete a competency |
| `delete_training_campaign` | `training.campaign.delete` | Delete a training campaign |
| `delete_training_course` | `training.course.delete` | Delete a training course |
| `excuse_enrolment` | `training.campaign.update` | Excuse a pending training enrolment (a leaver, a long absence) with a mandatory reason (RG-TRN-07). The enrolment leaves the completion rate's denominator and keeps its history; it can never be changed again. |
| `get_competency` | `training.competency.read` | Get a competency by ID |
| `get_competency_history` | `training.competency.read` | Return the change history of a competency: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_competency_matrix` | `training.competency.read` | Read the competency matrix (RG-TRN-14, RG-TRN-15): for every active person required to hold an active competency (through their roles or groups), one cell per required competency with its status (up_to_date, expiring within 60 days, expired, missing), the latest valid completion and its end of validity. Only completed enrolments count: a later fail does not remove a valid competency. |
| `get_training_campaign` | `training.campaign.read` | Get a training campaign by ID |
| `get_training_campaign_history` | `training.campaign.read` | Return the change history of a training campaign: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_training_campaign_progress` | `training.campaign.read` | Read the progress of a training campaign: enrolments by status (pending, completed, failed, excused, expired, total) and the completion rate, an integer percentage computed as completed / (all enrolments - excused ones) (RG-TRN-11), frozen once the campaign closes. |
| `get_training_course` | `training.course.read` | Get a training course by ID |
| `get_training_course_history` | `training.course.read` | Return the change history of a training course: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `import_training_completions` | `training.campaign.update` | Import completions into a running training campaign from a CSV given as text (RG-TRN-12, RG-TRN-13), for an export of a learning platform or a phishing simulation tool. Columns: email, completed_on (YYYY-MM-DD), optional score (0 to 100) and result (pass / fail). dry_run defaults to true and changes nothing: it reports what each line would do (complete, fail, already_done, unknown_person, not_in_audience, invalid). Call it again with dry_run=false, on the user's confirmation, to apply: only pending enrolments of people in the audience change, each keeping the file name and its SHA-256. |
| `list_competencys` | `training.competency.read` | List competencys with optional search and filters |
| `list_training_campaigns` | `training.campaign.read` | List training campaigns with optional search and filters |
| `list_training_courses` | `training.course.read` | List training courses with optional search and filters |
| `record_training_completion` | `training.campaign.update` | Record that a person completed a training (RG-TRN-08 to RG-TRN-10), as the trainer or the training manager: the date, an optional score, the 'mcp' channel and the caller as recorder, on a write-once enrolment. A score below the course's pass mark records a fail. The campaign must be running and the enrolment pending; the date can be at most 90 days before the launch and never in the future. |
| `training_campaign_allowed_transitions` | `training.campaign.read` | List the lifecycle transitions the caller may perform on a training campaign from its current state. |
| `training_course_allowed_transitions` | `training.course.read` | List the lifecycle transitions the caller may perform on a training course from its current state. |
| `transition_competency` | `training.competency.read` | Change the lifecycle state of a competency (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_training_campaign` | `training.campaign.read` | Change the lifecycle state of a training campaign (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_training_course` | `training.course.read` | Change the lifecycle state of a training course (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `update_competency` | `training.competency.update` | Update an existing competency |
| `update_training_campaign` | `training.campaign.update` | Update a training campaign. Everything is editable in draft; once launched, the course and the audience are fixed (RG-TRN-05) and only the name, message, due date, session details, trainer and scopes may change. |
| `update_training_course` | `training.course.update` | Update an existing training course |

## Trust Center

| Tool | Permission | Description |
| --- | --- | --- |
| `approve_trust_center_document_request` | `trust_center.document_request.approve` | Approve a gated-document request: issues a time-limited signed download link and emails it to the requester. |
| `batch_create_trust_center_certifications` | `trust_center.certification.create` | Create or upsert multiple trust center certifications in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_trust_center_documents` | `trust_center.document.create` | Create or upsert multiple trust center documents in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_trust_center_measures` | `trust_center.measure.create` | Create or upsert multiple trust center measures in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `batch_create_trust_center_subprocessors` | `trust_center.subprocessor.create` | Create or upsert multiple trust center subprocessors in one call (max 500). Non-atomic: valid items are applied even if others fail. Pass 'match_on' (a list of field names, e.g. ["name"]) to make the call idempotent: each item whose match_on values already exist is UPDATED in place instead of duplicated, so a failed import can be safely replayed. Returns per-item status (created / updated / error) with created, updated and error counts. |
| `create_trust_center_certification` | `trust_center.certification.create` | Create a new trust center certification |
| `create_trust_center_document` | `trust_center.document.create` | Create a new trust center document |
| `create_trust_center_measure` | `trust_center.measure.create` | Create a new trust center measure |
| `create_trust_center_subprocessor` | `trust_center.subprocessor.create` | Create a new trust center subprocessor |
| `delete_trust_center_certification` | `trust_center.certification.delete` | Delete a trust center certification |
| `delete_trust_center_document` | `trust_center.document.delete` | Delete a trust center document |
| `delete_trust_center_measure` | `trust_center.measure.delete` | Delete a trust center measure |
| `delete_trust_center_subprocessor` | `trust_center.subprocessor.delete` | Delete a trust center subprocessor |
| `get_trust_center_certification` | `trust_center.certification.read` | Get a trust center certification by ID |
| `get_trust_center_certification_history` | `trust_center.certification.read` | Return the change history of a trust center certification: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_trust_center_document` | `trust_center.document.read` | Get a trust center document by ID |
| `get_trust_center_document_history` | `trust_center.document.read` | Return the change history of a trust center document: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_trust_center_document_request` | `trust_center.document_request.read` | Get a Trust Center document request by ID. |
| `get_trust_center_measure` | `trust_center.measure.read` | Get a trust center measure by ID |
| `get_trust_center_measure_history` | `trust_center.measure.read` | Return the change history of a trust center measure: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `get_trust_center_settings` | `trust_center.settings.read` | Get the public Trust Center settings (publication switch, headline, intro, security contact, theme). |
| `get_trust_center_subprocessor` | `trust_center.subprocessor.read` | Get a trust center subprocessor by ID |
| `get_trust_center_subprocessor_history` | `trust_center.subprocessor.read` | Return the change history of a trust center subprocessor: field-level diffs, approval events and lifecycle transitions (with comments where recorded) merged into one reverse-chronological timeline. |
| `list_trust_center_certifications` | `trust_center.certification.read` | List trust center certifications with optional search and filters |
| `list_trust_center_document_requests` | `trust_center.document_request.read` | List Trust Center gated-document access requests (optionally filter by workflow_state). |
| `list_trust_center_documents` | `trust_center.document.read` | List trust center documents with optional search and filters |
| `list_trust_center_measures` | `trust_center.measure.read` | List trust center measures with optional search and filters |
| `list_trust_center_subprocessors` | `trust_center.subprocessor.read` | List trust center subprocessors with optional search and filters |
| `reject_trust_center_document_request` | `trust_center.document_request.approve` | Reject a pending gated-document request, or revoke access for an approved one. A comment is required. |
| `transition_trust_center_certification` | `trust_center.certification.read` | Change the lifecycle state of a trust center certification (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_trust_center_document` | `trust_center.document.read` | Change the lifecycle state of a trust center document (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_trust_center_measure` | `trust_center.measure.read` | Change the lifecycle state of a trust center measure (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `transition_trust_center_subprocessor` | `trust_center.subprocessor.read` | Change the lifecycle state of a trust center subprocessor (e.g. draft -> pending -> validated -> archived). The transition is validated against the entity's workflow: required permission, mandatory comment, and side effects (owner notification on submit, validation stamping). |
| `trust_center_certification_allowed_transitions` | `trust_center.certification.read` | List the lifecycle transitions the caller may perform on a trust center certification from its current state. |
| `trust_center_document_allowed_transitions` | `trust_center.document.read` | List the lifecycle transitions the caller may perform on a trust center document from its current state. |
| `trust_center_measure_allowed_transitions` | `trust_center.measure.read` | List the lifecycle transitions the caller may perform on a trust center measure from its current state. |
| `trust_center_subprocessor_allowed_transitions` | `trust_center.subprocessor.read` | List the lifecycle transitions the caller may perform on a trust center subprocessor from its current state. |
| `update_trust_center_certification` | `trust_center.certification.update` | Update an existing trust center certification |
| `update_trust_center_document` | `trust_center.document.update` | Update an existing trust center document |
| `update_trust_center_measure` | `trust_center.measure.update` | Update an existing trust center measure |
| `update_trust_center_settings` | `trust_center.settings.update` | Update the public Trust Center settings. Set is_published=true to expose the public page and API; false takes the whole Trust Center offline (404). |
| `update_trust_center_subprocessor` | `trust_center.subprocessor.update` | Update an existing trust center subprocessor |
