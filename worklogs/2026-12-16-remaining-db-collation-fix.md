# Worklog: remaining database collation cleanup

> Date: 2026-12-16
> Branch: `chore/scipal-rebuild-collation-fix`

## What was done

Backed up and rebuilt collation indexes for all remaining non-template databases with recorded 2.41:

- `postgres`, `template1`
- `scipal_v2`, `scipal_core_stream`, `scipal_dualwrite_soak`
- `scipal_staging_core`, `scipal_staging_rebuild`, `scipal_staging_code`
- `scipal_tenant_tenant-e2-demo`

Used the low-memory/no-parallel maintenance settings, then refreshed collation version.

## Issue

`scipal_tenant_tenant-e2-demo` first failed at `REINDEX DATABASE scipal_tenant_tenant-e2-demo` because the database name contains a hyphen; retried with the quoted identifier `"scipal_tenant_tenant-e2-demo"` and succeeded.

## Verification

All non-template databases now report `datcollversion = 2.36`; the final mismatch query returned no rows. App containers remained healthy/up.

Detailed backup paths, sizes and hashes are in `docs/ops/scipal-remaining-db-collation-fix-2026-12-16.md`.
