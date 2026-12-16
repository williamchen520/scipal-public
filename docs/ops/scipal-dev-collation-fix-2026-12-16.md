# `scipal_dev` collation version fix (2026-12-16)

> Scope: local `scipal_dev` database (development/test DB).
> Trigger: same PostgreSQL collation warning as `scipal_core` (recorded 2.41, container glibc 2.36).

## 1. Preconditions

- `scipal_dev` had 0 active connections at the time of maintenance.
- Production app containers were not stopped; `deploy-app-1` remained healthy and `deploy-watch-cron-1` remained up.
- Backup before maintenance:

```text
G:\sciPal_deploy\backups\scipal_dev_pre_reindex_20261216-212046.dump
size: 215,047 bytes
sha256: 9cbf52bb9081ba25da85f34bce37d5cf3ce34a02ff33a9576e5fc083db4c1d1f
pg_restore entries: 571
```

## 2. Commands and result

```sql
-- connected to scipal_dev, as container superuser scipal
REINDEX DATABASE scipal_dev;
ALTER DATABASE scipal_dev REFRESH COLLATION VERSION;
```

```text
REINDEX
ALTER DATABASE
NOTICE: changing version from 2.41 to 2.36
scipal_dev | 2.36
```

## 3. Verification

- Fresh `psql` connection to `scipal_dev` no longer emits the collation warning.
- 0 active connections before and after maintenance.
- App containers remained unchanged and healthy.

Remaining 2.41 databases include `scipal_rebuild` (about 6 GB), `scipal_code`, `scipal_docs`, `scipal_artifacts`, `scipal_trace`, plus legacy/test/staging databases. `scipal_tool_docs` already records 2.36.
