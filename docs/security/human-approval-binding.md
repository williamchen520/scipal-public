# Human Approval Binding — A5

Human approval is now validated as an object-bound, single-use decision in
addition to RBAC and route authorization.

## Approval record bindings

`services/governance/approvals.py` validates:

```text
workspace
action
target_type / target_id / target_digest
scope
expiry
used state / single use (replay rejection)
actor_id when require_actor=True
nonce when require_nonce=True
```

New optional parameters:

```text
ApprovalRecord.validate_use(..., actor_id, nonce, require_actor, require_nonce)
ApprovalRegistry.use(..., actor_id, nonce, require_actor, require_nonce)
```

Existing call sites keep backward-compatible defaults; bound callers opt in.

## Human action helper

`services/security/human_action.py` adds:

```text
require_human_approval(
    action, target_type, target_id, target_digest, scope,
    approval_id, nonce, approvals, require_nonce
)
```

It reads `X-SCIPAL-Approval-Id` / `X-SCIPAL-Approval-Nonce` (or JSON fields),
requires a user principal actor match, rejects expired/wrong-target/replayed
approvals, and audits denials.

RBAC remains separate: approval does not replace policy authorization.

## Route integration (F2)

`routes/artifacts.py` now requires a bound approval for:

```text
POST /api/artifacts/<artifact_id>/scope
  action=artifact.scope, target_type=artifact, target_id=<artifact_id>,
  target_digest=content_hash, scope=<requested scope>

POST /api/artifacts/<artifact_id>/promote
  action=artifact.promote, target_type=artifact, target_id=<artifact_id>,
  target_digest=content_hash, scope=<storage_mode>
```

Missing/wrong approval is rejected; local auth-disabled mode retains a local
no-op fallback for existing single-user tests.
