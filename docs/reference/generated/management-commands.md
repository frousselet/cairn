<!-- GENERATED FILE - DO NOT EDIT BY HAND.
     Rendered from the Django management-command registry by `python manage.py generate_docs`.
     Change the code, then re-run the command. CI fails on a stale page. -->

# Management commands

Commands Cairn adds on top of Django's own. Run them with `python manage.py <command>` (inside the container : `docker compose exec web python manage.py <command>`).

The ones meant to run on a schedule are covered in [../../technical/operations.md](../../technical/operations.md).

## Commands

| Command | App | Purpose |
| --- | --- | --- |
| `backup` | core | Write one archive holding the database and the media directory, with a manifest and a checksum for every file. Restore it with `manage.py restore`. |
| `compliance_snapshot` | compliance | Record the compliance of every active framework for today, the points of the 30-day trend of the overall compliance. Run it once a day. |
| `continuity_sweep` | continuity | Send the continuity reminders : exercises due within 30 days, exercises overdue and impact analyses past their review date (once, then every 7 days). Run daily. |
| `controls_sweep` | controls | Send the control test reminders (due within 14 days, overdue once then every 7 days) and recompute the effectiveness of every reportable control. Run daily. |
| `deliver_webhooks` | webhooks | Send the webhook deliveries that are due (one pass of the worker the server processes run). |
| `detect_spof` | assets | Detect Single Points of Failure (SPOF) in the dependency graph |
| `documents_sweep` | documents | Send the document review reminders (due within 30 days, overdue) and the acknowledgement reminders (7 days before a campaign's due date and the day after it). Run daily. |
| `expire_risk_acceptances` | risks | Set RiskAcceptance.status to EXPIRED for any active acceptance whose valid_until date has passed; print upcoming expirations within --reminder-days (default 30). |
| `generate_docs` | core | Generate the code-derived reference pages under docs/reference/generated/. |
| `mark_overdue_treatment_plans` | risks | Set RiskTreatmentPlan.status to OVERDUE when target_date is past and the plan is not already completed, cancelled or overdue. |
| `rebuild_semantic_index` | assistant | Build or refresh the requirement semantic search index. |
| `recalculate_compliance` | compliance | Recalculate compliance counts for all assessments, then propagate to requirements/sections/frameworks. |
| `refresh_mitre_attack` | risks | Refresh the MITRE ATT&CK catalogue from a JSON fixture. |
| `restore` | core | Replace the database and the media directory with the content of an archive made by `manage.py backup`. Every checksum is verified first, and a safety backup of the current state is taken before anything is replaced. |
| `training_sweep` | training | Send the training reminders (7 days before a campaign's due date and the day after it) and tell people whose competency expires within 60 days, once per completion. Run daily. |
| `vendor_assets` | core | Download the front-end libraries into static/vendor/ so the instance serves them from its own origin instead of a CDN. |
