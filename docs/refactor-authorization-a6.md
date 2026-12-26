# Refactor: A6 agent / tool / plugin authorization

[OVERWRITE_ALLOW]

## Why

The TS Agent policy existed but did not have a shared actor-kind policy for
agents, plugins and workers, and gateway/grant checks were not principal-aware.

## Implementation

```text
services/security/agent_authorization.py
  actor-kind default-deny policy
  human-only action deny for agent/plugin/worker/service
  authority-tool requires-human decision

services/agents/ts_agent_human_gate.py
services/agents/ts_agent_grant.py
  optional principal-aware actor policy

tests/test_ts_agent_policy.py
  agent human-only denial
  agent allowed/unknown action checks
  authority tool cannot escalate agent
```

## Invariants

```text
RBAC / object ACL / approval remain independent layers
grants cannot unlock authority tools
unknown actions and missing principals are denied
human-only actions require a human actor
```
