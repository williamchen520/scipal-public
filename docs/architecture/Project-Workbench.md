# Project Workbench

## Route

```text
/projects.html
```

## Association model

```text
project
  -> experiments   (project_id foreign key)
       -> runs      (experiment_id foreign key)

workspace
  -> claims
  -> reviews
  -> artifacts
```

The current schema has no `project_id` on claim/review/artifact. The workbench
therefore labels those as **workspace-level related assets**, not project
children. This is deliberate: no fake project foreign key.

## UI

```text
project list
project detail
  members
  related assets
    claims
    reviews
    artifacts
  experiments
    runs
```

Review/artifact links jump to their detail pages; claim links open the claim
workspace.

## Next step

If project-level traceability is required, add explicit link tables:

```text
project_claims(project_id, claim_id)
project_reviews(project_id, review_id)
project_artifacts(project_id, artifact_id)
```

Do not infer these links from timestamps or titles.
