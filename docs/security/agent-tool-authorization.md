# Agent / Tool / Plugin Authorization — A6

`services/security/agent_authorization.py` adds actor-kind authorization:

```text
authorize_actor_action(principal, action, stage=, tool_id=, approval_id=)
```

Default policy:

```text
missing principal              -> deny
unknown action                 -> deny
agent/plugin/worker/service + human-only action -> deny
agent/plugin/worker/service + authority tool (L3/L4) -> deny, requires human
agent allowed read/search/sandbox actions -> allow
human actor + human-only action -> allow (RBAC/approval still separate)
```

Human-only actions include:

```text
publish, release, finalize, approve, manage_*
tool_contract.release
tool.release.approve / retire
code.derivation.freeze
agent_task.approve
approval.write, claim.mutate, proposal.review
```

The TS Agent gateway and grant authorization accept an optional principal and
apply this actor-kind policy before tool execution. Grant allowlists cannot
unlock authority tools.

In auth-required mode (`SCIPAL_AUTH_REQUIRED=1`), a missing principal is denied
as `principal_required`; local auth-disabled mode keeps the legacy path for
existing single-user tests.
