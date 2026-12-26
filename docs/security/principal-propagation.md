# Principal Propagation — A2

## Context

`services/security/principal.py` now supports two propagation contexts:

```text
Flask request context:
  g.principal

worker / MCP context:
  contextvar via bind_principal(...)
```

`current()` resolves the request principal first, then the contextvar.

## Helpers

```text
require_principal()
  raises PrincipalRequired when no principal is available

bind_principal(principal)
  binds a principal for a worker/MCP execution scope

actor_for_write(default="human")
  returns authenticated user_id
  raises PrincipalRequired when auth is required and no principal exists
  uses the fallback only when SCIPAL_AUTH_REQUIRED is disabled

policy_principal()
  adapts the request principal to the A1 policy principal
```

## Route provenance

High-risk routes now derive the write actor from the current principal instead
of trusting a request-body actor:

```text
routes/proposals.py
routes/claims.py
routes/arbitration.py
routes/artifacts.py
routes/agent_tasks.py
```

`require_authorization(...)` is the negative-decision helper on the A1 policy
core; it raises `AuthorizationDenied` with the policy decision attached.

## Boundary

A2 is propagation and rejection of implicit anonymous writes. A3 is the
route/service enforcement rollout; A2 does not yet replace every service-layer
action check with the new policy core.
