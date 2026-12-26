# Object-Level ACL — A4

`services/security/object_acl.py` provides the object policy core:

```text
ObjectRef(resource_type, resource_id, workspace_id, owner_id, visibility)
authorize_object(principal, action, obj) -> ObjectDecision
visible_rows(principal, rows, ...)
```

Default policy:

```text
unknown action / visibility -> deny
auth-required missing principal -> deny
different workspace -> deny
private object + non-owner user -> deny
workspace-visible object + same workspace -> read allowed
owner + same workspace -> allowed
```

List and detail routes for claims, artifacts, and arbitration now share this
policy. Local auth-disabled mode keeps the local fallback used by existing
single-user tests.

## Current integration

```text
routes/claims.py
  detail before-request ownership
  list filtering

routes/artifacts.py
  detail before-request ownership
  list owner/workspace filtering remains through the manifest store

routes/arbitration.py
  claim/case workspace visibility

routes/hypotheses.py
  detail visibility and list filtering

routes/projects.py
  project list filtering and detail ACL

routes/experiments.py
  experiment list filtering and detail ACL

routes/reviews.py
  review list/detail visibility

routes/imports.py
  import detail/mutation ACL for read vs write

routes/protocols.py
routes/ingest.py
routes/proposals.py
  authenticated principal workspace overrides client workspace headers
```

Projects, experiments, reviews and imports now share object ACL checks while
retaining their service-level workspace/user scoping. RAG/Bio continue to use
their service-level workspace checks.
