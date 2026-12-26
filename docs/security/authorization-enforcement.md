# Authorization Enforcement — A3

## Route boundary

`services/security/enforcement.py` installs a Flask before-request gate after
authentication resolves the principal.

The gate applies to mutating requests on high-risk blueprints:

```text
bio, papers_actions, rag_control, review_projects, watch, claims,
code_libraries, protocols, imports, projects, review_actions, artifacts,
ledger, tenancy, experiments, agent_tasks, arbitration, proposal_review,
ingest, search_downloads, evidence, experiment_runs, hypotheses, libraries,
audit_queue, guard, reviews, webhooks
```

Decisions use the A1 policy core with the A2 principal adapter and workspace
scope. Denials are audited through the governance audit helper; local auth
disabled mode remains a local-only bypass.

## Service boundary

`require_service_authorization(action, resource=None)` is the service-layer
guard. It is wired into:

```text
services/claims/service.py
  create_claim, set_scope, set_writing_brief, decide, add_note

services/artifacts/manifest.py
  create_manifest, add_revision, set_scope, promote

services/arbitration/service.py
  ensure_case, transition_case

services/rag_control/finalization.py
  finalize

services/rag_control/adjudication.py
  add_adjudication, add_conflict

services/rag_control/plans.py
  create_plan, approve_plan, dispatch_plan

services/runtime/bio_cases.py
  BioCaseRegistry write methods

services/runtime/bio_incidents.py
  IncidentRegistry write methods

services/runtime/bio_sampling.py
  SamplingRegistry write methods

services/runtime/bio_validation.py
  ValidationRegistry write methods

services/runtime/bio_steps.py
  BioStepRegistry write methods

services/imports/session.py
  import write entrypoints

services/tenancy/service.py
  create_workspace, add_member

services/plugins/runner.py
  PluginRunner.run
```

A3 service rollout is complete for the high-risk domains: claims, arbitration,
artifacts, RAG control, Bio, tenancy, imports, and plugin runner.

## Error behavior

```text
no principal in auth-required mode -> 401 / PrincipalRequired
policy denies                      -> 403 / AuthorizationDenied
audit failure                      -> logged, denial still returns 403
local auth-disabled mode            -> local fallback
```
