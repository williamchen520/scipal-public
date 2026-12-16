# `scipal_core` collation version fix (2026-12-16)

> Scope: local `scipal_core` only (first validation step before other active databases).
> Trigger: PostgreSQL warned `database "scipal_core" has a collation version mismatch`
> Root cause: data directory was created/restored under glibc collation version 2.41, while the running `scipal-pg` container provides glibc 2.36 (Debian 12).

## 1. Scope and preconditions

- Container: `scipal-pg` (`pgvector/pgvector:pg16`, PostgreSQL 16.16, Debian 12 / glibc 2.36)
- Data directory bind mount: `G:\sciPal_deploy\pgdata`
- Backup before maintenance: `G:\sciPal_deploy\backups\scipal_core_pre_reindex_20261216-211736.dump`
  - Format: PostgreSQL custom dump
  - Size: 6,400,698 bytes
  - SHA-256: `e8eceb09d735297f38dca1c6dfed55d63fa2d477f785adfd129fb868341e5edb`
  - `pg_restore --list` entries: 1083
- App containers `deploy-app-1` and `deploy-watch-cron-1` were stopped during the operation and restarted afterwards.

## 2. Commands executed

```sql
-- connected to scipal_core, as container superuser scipal
REINDEX DATABASE scipal_core;
ALTER DATABASE scipal_core REFRESH COLLATION VERSION;
```

Output:

```text
REINDEX
ALTER DATABASE
NOTICE: changing version from 2.41 to 2.36
```

## 3. Verification

```text
scipal_core | 2.36
```

- A new `psql` connection to `scipal_core` no longer emits the collation warning.
- Container status after restart: `deploy-app-1` healthy, `deploy-watch-cron-1` up.
- `GET http://127.0.0.1:5000/api/health` returned HTTP 200 (`status=ok`, service `sci-pal`).

## 4. Remaining databases

Other databases still record 2.41 and are intentionally untouched in this first step:

- active next candidates: `scipal_dev`, `scipal_rebuild`, `scipal_code`, `scipal_docs`, `scipal_tool_docs`, `scipal_artifacts`, `scipal_trace`
- legacy/test/staging: `scipal_v2`, `scipal_core_stream`, `scipal_dualwrite_soak`, `scipal_staging_*`, `scipal_tenant_tenant-e2-demo`
- `scipal_tool_docs` already records 2.36.

`scipal_rebuild` (about 6 GB, 115 indexes) should get a separate maintenance window.
