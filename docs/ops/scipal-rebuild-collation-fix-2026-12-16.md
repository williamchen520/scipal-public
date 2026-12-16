# `scipal_rebuild` collation version fix (2026-12-16)

> Scope: local `scipal_rebuild` corpus/read database (~6 GB, 115 indexes).
> Trigger: stored `datcollversion` 2.41 on a 2.36 (Debian 12) container.

## 1. Preconditions and backup

- Active connections: 2 idle `scipal_corpus_reader` connections; `deploy-app-1` and `deploy-watch-cron-1` were stopped for maintenance and restarted afterwards.
- Free disk on `G:`: about 76 GB.
- Backup (custom format, outside repository):

```text
G:\sciPal_deploy\backups\scipal_rebuild_pre_reindex_20261216-213217.dump
size: 1,168,947,085 bytes
sha256: daecf5557b385bc48d690fcd2c1966480c4b385731ae9631f680f842ee410e2a
pg_restore entries: 425
```

## 2. First attempt and diagnosis

Attempted:

```sql
REINDEX DATABASE scipal_rebuild;
```

It failed before completion with:

```text
ERROR: could not resize shared memory segment "/PostgreSQL.2443311570" to 1070665888 bytes: No space left on device
```

Diagnosis:

```text
container /dev/shm: 64 MB
maintenance_work_mem: 1 GB
max_parallel_maintenance_workers: 4
```

The database was still at `datcollversion = 2.41`; the backup remained valid.

## 3. Successful attempt

Restarted the maintenance with app containers stopped and a low-parallelism maintenance session:

```sql
SET max_parallel_maintenance_workers = 0;
SET maintenance_work_mem = '256MB';
REINDEX DATABASE scipal_rebuild;
ALTER DATABASE scipal_rebuild REFRESH COLLATION VERSION;
```

Result:

```text
SET
SET
REINDEX
ALTER DATABASE
NOTICE: changing version from 2.41 to 2.36
scipal_rebuild|2.36
```

PostgreSQL emitted a performance notice for the HNSW index:

```text
NOTICE: hnsw graph no longer fits into maintenance_work_mem after 70801 tuples
DETAIL: Building will take significantly more time.
HINT: Increase maintenance_work_mem to speed up builds.
```

The rebuild completed successfully, and `paragraph_embeddings_hnsw` (1326 MB) is valid.

## 4. Verification

```text
scipal_rebuild | 2.36
paragraph_embeddings_hnsw | indisvalid = t | 1326 MB
deploy-app-1 | healthy
deploy-watch-cron-1 | up
GET /api/health | HTTP 200
```

## 5. Remaining 2.41 databases

Active databases are now 2.36 except `scipal_tool_docs`, which was already 2.36. Remaining 2.41 entries are system/legacy/test/staging databases:

```text
postgres
scipal_core_stream
scipal_dualwrite_soak
scipal_staging_code
scipal_staging_core
scipal_staging_rebuild
scipal_tenant_tenant-e2-demo
scipal_v2
```

These were intentionally left untouched.
