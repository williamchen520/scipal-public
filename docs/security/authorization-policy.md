# Authorization Policy Core

## Interface

```python
Decision = authorize(principal, action, resource)
```

The core is pure and has no I/O. It lives in
`services/security/authorization.py`.

`Decision` fields:

```text
allowed
reason
policy
actor
action
resource
```

## Default behavior

```text
missing principal      -> deny
invalid resource       -> deny
unknown resource kind  -> deny
unknown action         -> deny
missing membership     -> deny
role lacks action      -> deny
```

No unknown action or resource is accepted by default.

## Actions

Canonical actions:

```text
read
write
review
finalize
publish
release
execute_run
manage_members
manage_workspace
manage_tenant
manage_plugin
invoke_agent_tool
export_data
```

Legacy names (`write_own`, `review_evidence`, etc.) and capability names
(`tenant.publish`, `platform.tenant.manage`, etc.) resolve through one explicit
alias table.

## Scope rules

```text
platform scope  -> platform_owner capability actions
tenant scope    -> tenant membership role
workspace scope -> workspace membership role
library scope   -> library tenant membership, narrowed to read/write/export_data
```

## Migration position

This is A1 only. Existing route handlers and services are not yet required to
call this interface. A2 propagates principals, and A3 moves high-risk route and
service checks onto this policy core.
