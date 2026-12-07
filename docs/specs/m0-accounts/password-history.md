# PasswordHistory

`accounts.models.password_history.PasswordHistory`

The hashes of a person's last passwords, so that one of them cannot be set again ([RP-03](README.md#32-password-management-rules)).

| Field | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK, auto-generated | Unique identifier |
| `user_id` | relation | FK → User, deleted with the account | The person the password belonged to |
| `password` | string | required | The hash, exactly as `User.password` held it. The password itself is never stored |
| `created_at` | datetime | auto, indexed | When the password was set |

## Rules

- A row is written each time a password is set, by any surface (profile, activation link, account created with a password, `createsuperuser`) : `accounts.validators.PasswordHistoryValidator.password_changed`, which Django calls once the account is saved.
- Only the most recent `PASSWORD_HISTORY_COUNT` rows of a person are kept (default **5**); older ones are deleted when a new one is written. `0` turns the rule off : nothing is recorded or checked.
- A new password is refused when it matches the current password or one of the kept hashes, with the translated message *This password is one of your last 5. Choose a password you have not used recently.* An account with no row yet (created before the rule) still has its current password refused.
- An unusable password (an invited account before activation, an account that signs in through single sign-on) is not recorded.
- The table has no history of its own : a historical copy would keep the hashes that the pruning removes.
- The rows are in the database and therefore in every backup (`manage.py backup`), and come back with a restore.
