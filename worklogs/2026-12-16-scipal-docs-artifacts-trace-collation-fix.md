# Worklog: scipal_docs / scipal_artifacts / scipal_trace collation fix

> Date: 2026-12-16
> Branch: `chore/collation-fix-docs-artifacts-trace`

## What was done

- Confirmed 0 active connections for all three databases; no app downtime.
- Backed up each database (custom pg_dump, SHA-256 recorded).
- Ran `REINDEX DATABASE <db>` and `ALTER DATABASE <db> REFRESH COLLATION VERSION` for:
  - `scipal_docs` (61.8 MB)
  - `scipal_artifacts` (7.9 MB)
  - `scipal_trace` (8.0 MB)

## Verification

```text
scipal_docs       | 2.36
scipal_artifacts  | 2.36
scipal_trace      | 2.36
```

`deploy-app-1` stayed healthy and `/api/health` returned 200.

## Next

`scipal_rebuild` (~6 GB, 115 indexes) remains pending a dedicated maintenance window. Legacy/test/staging databases are still 2.41 by choice; `scipal_tool_docs` is already 2.36.
