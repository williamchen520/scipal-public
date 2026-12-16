# Worklog: scipal_rebuild collation version fix

> Date: 2026-12-16
> Branch: `chore/scipal-rebuild-collation-fix`

## What was done

- Backed up `scipal_rebuild` before maintenance.
- First `REINDEX DATABASE` failed with shared memory allocation error because `/dev/shm` is 64 MB, `maintenance_work_mem` was 1 GB, and `max_parallel_maintenance_workers` was 4.
- Retried with app containers stopped and:
  - `max_parallel_maintenance_workers = 0`
  - `maintenance_work_mem = '256MB'`
- Ran `REINDEX DATABASE scipal_rebuild` and `ALTER DATABASE scipal_rebuild REFRESH COLLATION VERSION`.
- Restarted containers and verified health.

## Evidence

```text
backup: G:\sciPal_deploy\backups\scipal_rebuild_pre_reindex_20261216-213217.dump
size: 1,168,947,085 bytes
sha256: daecf5557b385bc48d690fcd2c1966480c4b385731ae9631f680f842ee410e2a
pg_restore entries: 425

scipal_rebuild | 2.36
paragraph_embeddings_hnsw | valid | 1326 MB
deploy-app-1 healthy; /api/health HTTP 200
```

The HNSW index rebuild emitted a notice that the graph did not fit into 256 MB `maintenance_work_mem` after 70,801 tuples; it nevertheless completed and the index is valid.

## Remaining

System/legacy/test/staging databases still at 2.41 (`postgres`, `scipal_core_stream`, `scipal_dualwrite_soak`, staging, tenant demo, `scipal_v2`). Active databases are all 2.36, except `scipal_tool_docs` which was already 2.36.
