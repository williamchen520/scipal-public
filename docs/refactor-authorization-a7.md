# Refactor: A7 policy audit and staged rollout

[OVERWRITE_ALLOW]

## Why

A3-A6 decisions were enforced but did not share standard audit fields,
metrics or an explicit rollout mode.

## Implementation

```text
services/security/policy_audit.py
  record_policy_decision with standard audit fields
  in-memory allow/deny metrics
  explicit enforce/shadow rollout flag with fail-closed unknown values

services/security/enforcement.py
  route and service decisions record metrics/audit
  shadow mode observes denials without blocking

services/security/policy_audit.py tests
  allow/deny metric reasons
  default/enforce invalid-mode behavior
  shadow denial observation
```

## Compatibility

```text
default mode = enforce
local auth-disabled mode still returns before policy evaluation
unknown rollout mode -> enforce (never silent off)
audit failures never turn policy decisions into server errors
```
