# Worklog: code API health 500 fix

> Date: 2026-12-16
> Branch: `fix/code-api-health`

## What was done

- Confirmed the code API `/health` 500 was caused by its process environment holding an invalid reader DSN, not by the `scipal_code` collation mismatch.
- Updated `G:\runs\code_rag.env`:
  - use the correct local reader DSN;
  - add the internal token;
  - remove the BOM-prefixed stale owner DSN entry.
- Restarted the code API through `G:\runs\start_code_api.cmd`.
- Verified `/health` with the internal token returns HTTP 200.

## Evidence

```text
GET /health (with internal token) -> 200
code API database: scipal_code
schema_version: 1
libraries: 13
snapshots: 13
units: 25756
missing_embeddings: 7115
indexable_units: 22624
embedding_coverage: 0.6855
ok: false
degraded: true
```

## Remaining

- Code embedding backfill was completed: 7115 vectors added for `lib_scipal_self`; health is now `ok: true`, `degraded: false`, `embedding_coverage: 1.0`, `missing_embeddings: 0`.
- A correct owner DSN may be required for code API write endpoints; the current service uses reader credentials for the verified read/health path.
- The earlier secret exposure still requires human rotation of the exposed credentials.

## Embedding backfill

- Backup: `G:\sciPal_deploy\backups\scipal_code_pre_embedding_20261216-223021.dump` (48,639,125 bytes, sha256 `04781b6a0ebfa6c981afceb429c9108b8d493cbcf32acd23cfcf18df1bb440db`).
- Generated embeddings on CUDA with model `G:/models/bge-small-zh-v1.5`; loaded 7115 rows via a temporary table and container superuser psql.
- Final health: HTTP 200, `ok: true`, `degraded: false`, coverage 1.0.
