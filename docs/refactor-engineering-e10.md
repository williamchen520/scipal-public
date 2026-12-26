# Refactor: E10 On-demand Permission Dimensions

[OVERWRITE_ALLOW]

## Why

A0-A8 covered RBAC, object ACL, approvals and actor-kind policy, but there was
no composable business dimension surface for data access, compute, network
and file-write authority.

## Implementation

```text
services/security/permission_dimensions.py
  DimensionClaim validation
  DIMENSION_LEVELS
  SOURCE_PRECEDENCE
  resolve_dimensions
  authorize_dimensions
  authorize_actor_dimensions

tests/test_ts_agent_threat_model.py
  deny-overrides-allow and conflict flag
  missing dimension default-deny
  required dimensions and base authorization
  agent human-only action cannot be escalated
```

## Design constraints

```text
no OPA/Cedar dependency
legacy authorization remains the base gate
dimensions are additive deny/allow claims with fixed precedence
unknown values fail closed
```
