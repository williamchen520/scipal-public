# Refactor: A2 principal propagation

[OVERWRITE_ALLOW]

## Why

High-risk routes still allowed implicit actor fallbacks and one route trusted a
request-body `actor`. A1 had a policy core but no principal propagation contract.

## Implementation

```text
services/security/principal.py
  contextvar propagation for worker/MCP contexts
  bind_principal / require_principal
  actor_for_write
  policy_principal adapter to A1 policy principal

services/security/authorization.py
  AuthorizationDenied
  require_authorization negative-decision helper

routes/proposals.py
routes/claims.py
routes/arbitration.py
routes/artifacts.py
routes/agent_tasks.py
  write actor derived from authenticated principal
  auth-disabled local fallback only

tests/test_principal.py / tests/test_authorization_policy.py
  propagation, anonymous rejection, policy adapter, negative decision
```

## Verification

```text
targeted principal/policy tests: 20 tests OK
full local gate: 2803 tests, OK (skipped=0)
```
