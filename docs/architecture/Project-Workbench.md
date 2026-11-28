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

Explicit link tables:

```text
project_claims(project_id, claim_id, workspace_id, linked_by, linked_at)
project_reviews(project_id, review_id, workspace_id, linked_by, linked_at)
project_artifacts(project_id, artifact_id, workspace_id, linked_by, linked_at)
```

Links are created only by an explicit human action and are constrained to the
project workspace.

## Timeline view

`时间线 / 列表` switches the recent-activity rendering. Timeline groups rows by
the date prefix of their timestamp; pagination and filters still apply.

## Activity pagination

The recent-activity list starts at 8 rows and exposes `加载更多` until the
filtered set is exhausted. Exports still include the full filtered set.

## Activity preferences

The recent-activity type and time window are stored per project in
`localStorage` under `scipal.project.activity.<project_id>`. No server state is
created.

## Import project JSON

`导入 JSON` reads the exported project object and:

```text
POST /api/projects
POST /api/projects/<new>/links for claims/reviews/artifacts
```

Links require a human action token. Targets are validated against the current
workspace; missing targets abort the import.

## Import preview

`预览导入` parses the JSON and shows project name plus claim/review/artifact
link counts before anything is created. `确认导入` then runs the same import
path, so the preview has no side effects.

## Import report

Import continues past missing targets and reports:

```text
linked=N
skipped=M
kind:target (error)
```

The project itself is still created; skipped links are not silently treated as
success.

## Copy project

`复制项目` calls the existing `POST /api/projects/<id>/copy` and opens the copy.
It copies project membership/experiment structure as implemented by the
projects service; it does not copy workspace-level links.

## Export XLSX

`导出 XLSX` downloads a multi-sheet workbook:

```text
Summary
Experiments
Claims
Reviews
Artifacts
H5
```

The H5 sheet only includes tickets for explicitly linked claims.

## Export project JSON

`导出 JSON` writes the same project data as a machine-readable object:
project, metrics, experiments, explicit links, and filtered activity.

## H5 digest in exports

Summary includes `pending_reviewing` / `overdue`; JSON includes `h5_digest`.
The ticket list follows.

## H5 tickets in exports

Project summary and JSON include the H5 tickets for linked claims:

```text
claim_id / state / overdue / age_hours
```

## Export project summary

`导出项目摘要` writes one Markdown file containing project identity, metrics,
H5 counts, experiments, linked claims/reviews/artifacts, and the filtered recent
activity list.

## Export activity CSV

`导出 CSV` writes the same filtered activity list with columns:

```text
timestamp,kind,label,project_id
```

## Export activity

`导出活动` writes the currently filtered activity list as Markdown:

```text
type filter + time window
generated_at
each row: timestamp / kind / label
```

## H5 digest

Project home shows H5 pending/reviewing and overdue counts **only for claims
explicitly linked to the project**. If no claims are linked, counts stay zero.

## Member audit

Adding or changing a project member writes:

```text
action: project.member.upsert
target: project_id
detail: {user_id, role}
```

Removing a member writes `project.member.remove` with `{user_id}`.

Project audit queries `public.tenancy_audit` so workspace search_path cannot hide
events.

It appears in the project audit table and CSV.

## Project audit

`GET /api/projects/<id>/audit` returns up to 100 `tenancy_audit` rows whose
`target` is the project_id. The project page shows time / actor / action /
target / detail.

## Export audit CSV

`导出审计 CSV` writes the currently loaded audit rows with columns
`timestamp,actor,action,target,detail`.

## Project search

The search box is persisted in `scipal.project.search`; `Ctrl/Cmd+K` focuses it.
It filters by name, description, or project_id over the loaded list.

The sidebar search filters by project name, description, or project_id. It is
client-side over the already loaded project list.

## Dashboard

```text
experiments
runs (sum over up to 20 experiments)
linked claims
linked reviews
linked artifacts
```

## Recent activity

The detail page merges:

```text
linked claims
linked reviews
linked artifacts
experiments
```

by timestamp and shows the latest 8. The activity list can be filtered by
claim / review / artifact / experiment, and by time window:

```text
all
last 7 days
last 30 days
```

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

## API

```text
GET    /api/projects/<project_id>/links
POST   /api/projects/<project_id>/links
DELETE /api/projects/<project_id>/links/<kind>/<target_id>
```

`POST` and `DELETE` require `X-SCIPAL-Human-Action`.

No links are inferred from timestamps or titles.
