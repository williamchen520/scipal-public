# Legacy Authorization Cleanup — A8

The legacy `authorize(user_id, workspace_id, action, db_path=...)` API remains
as a compatibility adapter, but it no longer owns a second role-permission
implementation.

## Single policy route

```text
services/tenancy/pg_service.py::authorize
  -> services/security/authorization.py::authorize(legacy_only=True)
  -> A1 role/capability policy
```

The adapter keeps legacy action specificity (`write_own` vs `write_workspace`)
through `legacy_actions_for_role`, so existing legacy semantics are preserved,
while role/capability tables live in one policy source.

```text
services/tenancy/service.py::authorize
  compatibility facade

tests/support/tenancy_memory.py::authorize
  same A1 compatibility adapter for the in-memory tenancy backend

routes/tenancy.py::role
  returns actions through legacy_actions_for_role
```

## Retired duplication

```text
per-route ROLE_PERMISSIONS checks replaced by the A1 adapter
duplicate role decision logic removed from the tenancy memory backend
```

## F6 call-site convergence

Production route call sites now pass canonical actions:

```text
read_workspace -> read
write_own -> write
write_workspace -> manage_workspace
review_evidence -> review
finalize_review -> finalize
```

The legacy `pg_service.authorize(user_id, workspace, action)` boundary still
accepts legacy names for external compatibility, but route/service callers use
canonical actions and there is no second route-level role check.
