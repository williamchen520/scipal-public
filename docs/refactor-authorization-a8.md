# Refactor: A8 legacy authorization cleanup

[OVERWRITE_ALLOW]

## Why

After A1-A7 the legacy tenancy `authorize()` path still duplicated role
permission checks, and routes returned role actions from a separate table.

## Implementation

```text
services/tenancy/pg_service.py
  authorize delegates to A1 policy with legacy_only=True
  legacy action specificity preserved through legacy_actions_for_role

tests/support/tenancy_memory.py
  in-memory adapter uses the same A1 policy route

services/security/authorization.py
  legacy_only option on effective_actions/authorize
  legacy_actions_for_role helper

routes/tenancy.py
  role endpoint uses legacy_actions_for_role

tests/test_authorization_policy.py
  legacy role actions match the policy table
```

## Invariants

```text
one policy implementation for production and in-memory tenancy adapters
legacy action names and PI write_own/write_workspace distinction preserved
unknown legacy actions still raise
default A1 behavior keeps capability actions
```
