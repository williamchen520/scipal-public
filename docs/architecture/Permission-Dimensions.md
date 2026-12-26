# On-demand Permission Dimensions (E10)

`services/security/permission_dimensions.py` adds business dimensions while
leaving RBAC, object ACL, approval binding and actor-kind policy authoritative.

## Dimensions and levels

```text
data_access : none / metadata / schema / approved / raw
compute     : none / sandbox / local / hpc / device
network     : none / allowlist / egress
file_write  : none / workspace / tmp / outside
```

Claims are validated before resolution. Unknown dimensions, effects, sources
or levels fail closed.

## Conflict precedence

```text
explicit_deny
human_approval_deny
object_acl_deny
tenant_policy_deny
agent_policy_deny
role_deny
explicit_allow
human_approval_allow
object_acl_allow
tenant_policy_allow
role_allow
agent_policy_allow
```

All deny sources outrank all allow sources. Within a side, the listed source
precedence wins. No claims for a dimension means default-deny.

## Composition

```text
authorize_dimensions(claims, required=..., base_allowed=...)
authorize_actor_dimensions(principal, action, claims, ...)
```

An allow dimension decision can never upgrade a denied base authorization.
Human-only actions remain denied to agents even when all dimension claims
allow.
