# Refactor: A5 human approval binding

[OVERWRITE_ALLOW]

## Why

Object-bound approvals existed in `services/governance/approvals.py`, but
actor and nonce were not enforceable and there was no single human-action
helper binding all request context to an approval record.

## Implementation

```text
services/governance/approvals.py
  ApprovalRecord.validate_use actor/nonce binding
  ApprovalRegistry.use opt-in require_actor/require_nonce

services/security/human_action.py
  require_human_approval helper
  X-SCIPAL-Approval-Id / X-SCIPAL-Approval-Nonce parsing
  denial audit

tests/test_human_approvals.py
  wrong actor rejected
  wrong/missing nonce rejected

tests/test_human_action.py
  bound approval success/replay rejection
  wrong actor and wrong target rejection
```

## Invariants

```text
approval remains separate from RBAC
single-use approvals reject replay
expiry and target/action/scope bindings stay enforced
legacy call sites keep backward-compatible defaults
```
