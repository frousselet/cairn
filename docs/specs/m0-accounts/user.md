# User

`accounts.models.user.User`

Represents a user of the Cairn platform.

| Field | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK, auto-generated | Unique identifier |
| `email` | string | required, unique, email format | Email address (sign-in identifier) |
| `first_name` | string | required, max 150 | First name |
| `last_name` | string | required, max 150 | Last name |
| `display_name` | string | computed or overridden, max 255 | Display name (`first_name last_name` by default) |
| `job_title` | string | optional, max 255 | Job title / position |
| `department` | string | optional, max 255 | Division / department |
| `phone` | string | optional, max 50 | Phone number |
| `avatar` | image | optional | Profile picture |
| `password` | string | required, hashed | Password (bcrypt/argon2) |
| `is_active` | boolean | required, default true | Active account |
| `is_staff` | boolean | required, default false | Access to the Django administration interface |
| `groups` | relation | M2M → Group | Membership groups |
| `language` | enum | required, default `fr` | Preferred interface language (`fr`, `en`) |
| `timezone` | string | required, default `Europe/Paris` | Time zone |
| `theme_preference` | enum | required, default `system` | Preferred display theme (`light`, `dark`, `system`). `system` follows the operating system preference via `prefers-color-scheme` and reacts to its changes in real time. The preference is rendered server-side (`data-theme-preference` attribute on `<html>`) to avoid any incorrect theme flash on load, with a `localStorage` fallback then `prefers-color-scheme` for unauthenticated pages (login, OAuth authorize) |
| `notification_preferences` | json | optional | Notification preferences (email, in-app) |
| `last_login` | datetime | auto | Last sign-in date |
| `password_changed_at` | datetime | auto | Date of the last password change |
| `identity_provider` | string | optional, max 255, read only | Issuer (OpenID Connect) or entity ID (SAML) of the identity provider the person signs in with, set at their first single sign-on |
| `external_id` | string | optional, max 255, read only | Subject the identity provider names the person by. Unique with `identity_provider` when set : it finds the account at each single sign-on, whatever the email becomes |
| `failed_login_attempts` | integer | auto, default 0 | Number of consecutive failed login attempts |
| `locked_until` | datetime | optional | Account lock end date |
| `created_by` | relation | FK → User, optional | Account creator (null if self-registration) |
| `created_at` | datetime | auto | Creation date |
| `updated_at` | datetime | auto | Last modification date |

> Note: The `email` field is the unique sign-in identifier. It replaces Django's default `username` field.

## Provisioning by invitation

A user can be provisioned without a password (needed for programmatic imports that must reference an owner / reviewer). The MCP tool `create_user` and the API endpoint `POST /api/v1/users/invite/` (both gated by `system.users.create`) create the account with an **unusable password** and return a single-use `activation_url`. The invitee opens that link (`/accounts/activate/<uidb64>/<token>/`, unauthenticated) to set their first credential; setting it invalidates the token. Roles are assigned by group name at creation. The invitation is recorded in the access log (`user_invited`), and the activation as `account_activated`. No plaintext password ever crosses the API / MCP boundary.

## Provisioning by single sign-on

An account can also be created at a person's first sign-in through the identity provider (`SSO_CREATE_USERS`, off by default) : email, first and last name come from what the provider asserted, `identity_provider` and `external_id` from its identity, and the password is unusable (the person signs in through the provider only). An existing account with the same email is linked only when `SSO_LINK_EXISTING_USERS` is on and it carries no other identity. Both are recorded in the access log (`sso_account_created`, `login_success` with `{"method": "oidc" | "saml", "linked": true}`). See the [single sign-on rules](README.md#83-single-sign-on-sso).
