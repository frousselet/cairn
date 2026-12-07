# AccessLog

`accounts.models.access_log.AccessLog`

Records every authentication event for traceability and anomaly detection.

| Field | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK, auto-generated | Unique identifier |
| `timestamp` | datetime | auto | UTC timestamp |
| `user_id` | relation | FK → User, optional | User (null if the sign-in failed on a non-existent account) |
| `email_attempted` | string | required | Email used for the attempt |
| `event_type` | enum | required | `login_success`, `login_failed`, `logout`, `token_refresh`, `password_change`, `password_reset_request`, `password_reset_complete`, `account_locked`, `account_unlocked`, `passkey_login_success`, `passkey_login_failed`, `passkey_registered`, `passkey_deleted`, `impersonation_start`, `impersonation_stop`, `user_invited`, `account_activated`, `sso_login_failed`, `sso_account_created` |
| `ip_address` | string | required | IP address |
| `user_agent` | string | optional | User-agent |
| `failure_reason` | string | optional | Reason for the failure (e.g. `invalid_password`, `account_locked`, `account_inactive`) |
| `metadata` | json | optional | Additional data. A sign-in through an identity provider records `method` (`oidc`, `saml`), and `linked`, `groups_added`, `groups_removed` when they apply; a refused one its `reason` (for example `signature_not_verified`, `no_account`) |
