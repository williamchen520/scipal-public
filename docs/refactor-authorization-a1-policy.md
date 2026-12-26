# Refactor: A1 — authorization policy core

[OVERWRITE_ALLOW]

## Why

The A0 inventory found authentication and local gates but no single pure
policy interface that unifies legacy actions and capabilities with default
deny behavior.

## Implementation

```text
services/security/authorization.py
  Resource parser (platform/tenant/workspace/library)
  Decision
  authorize(principal, action, resource)
  legacy action and capability alias maps
  role-derived effective actions
  default deny for unknown/invalid/missing inputs
  action_aliases() migration view

tests/test_authorization_policy.py
  allow/deny cases, scope narrowing, platform scope, aliases,
  unknown action/resource, missing principal, serialization
```

## Verification

```text
tests.test_authorization_policy: 10 tests, OK
```
