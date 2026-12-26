# Refactor: A3 authorization enforcement slice

[OVERWRITE_ALLOW]

## Why

A2 established principal propagation but high-risk mutations still lacked a
central route gate and core service guards.

## Implementation

```text
services/security/enforcement.py
  route before-request gate for high-risk mutating blueprints
  policy decision through A1 + A2 principal adapter
  denial audit attempt
  require_service_authorization service helper

api_server_factory.py
  installs authorization hook after auth hook

routes/tenancy.py
  login stores the workspace membership role for policy principal mapping

services/claims/service.py
  guards create_claim, set_scope, set_writing_brief, decide, add_note

services/artifacts/manifest.py
  guards create_manifest, add_revision, set_scope, promote

services/arbitration/service.py
  guards ensure_case, transition_case

services/rag_control/finalization.py
  guards finalize

services/rag_control/adjudication.py
  guards add_adjudication, add_conflict

services/rag_control/plans.py
  guards create_plan, approve_plan, dispatch_plan

tests/test_authorization_policy.py
  owner allow / viewer deny route guard
  viewer deny service guard before database
```

## Status

```text
route-level high-risk enforcement: implemented
claims/artifacts service guards: implemented
arbitration/RAG control service guards: implemented
remaining high-risk service entrypoints: continue A3 rollout
```
