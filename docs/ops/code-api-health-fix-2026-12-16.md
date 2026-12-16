# code API health 500 fix (2026-12-16)

> Scope: local host code-rag service on `127.0.0.1:5010`.
> Symptom: `GET /health` returned HTTP 500 while `scipal_code` collation was being repaired.

## 1. Root cause

The running code API process had a stale/invalid `SCIPAL_CODE_READ_DSN` credential, so database connections failed authentication. Its environment file `G:\runs\code_rag.env` also had:

- a BOM on the first key (`SCIPAL_CODE_DSN`), so the variable was stored with a BOM-prefixed name and not read;
- an invalid owner DSN that was not suitable for the current container credentials.

The database itself was reachable; `scipal_code` collation is 2.36 and no warning remains.

## 2. Local service fix

`G:\runs\code_rag.env` was updated outside the repository to contain:

```text
SCIPAL_CODE_READ_DSN=<correct local reader DSN>
SCIPAL_INTERNAL_TOKEN=<deploy internal token>
```

The stale BOM-prefixed / invalid owner DSN lines were removed. No secret values are included in this report.

The old code API processes were stopped and restarted through the existing launcher:

```text
G:\runs\start_code_api.cmd
```

## 3. Verification

```text
GET /health with X-SCIPAL-Internal-Token -> HTTP 200
```

Response summary:

```json
{
  "module_id": "code",
  "schema_version": 1,
  "expected_schema_version": 1,
  "libraries": 13,
  "snapshots": 13,
  "units": 25756,
  "active_snapshots": 13,
  "missing_embeddings": 7115,
  "indexable_units": 22624,
  "embedding_coverage": 0.6855,
  "ok": false,
  "degraded": true
}
```

The HTTP 500 is fixed; the remaining `ok: false` is a data/index state issue (7115 missing embeddings), not a service startup or authentication failure. Without the internal token the endpoint now correctly returns 401 because the code API now has token authentication configured.

## 4. Follow-up

- Missing embeddings were backfilled after this fix: health now reports `ok: true`, `degraded: false`, `embedding_coverage: 1.0`, `missing_embeddings: 0` (see below).
- Code API write endpoints that require owner privileges may need an owner DSN rather than the reader DSN; they were not part of the health verification.
- The earlier secret-exposure incident remains a separate credential-rotation action for the human owner.

## 5. Embedding backfill

- Affected library: `lib_scipal_self` (7115 indexable units, 0 embedded).
- Model: `G:/models/bge-small-zh-v1.5`, dimension 512, CUDA encoding.
- Pre-backfill backup: `G:\sciPal_deploy\backups\scipal_code_pre_embedding_20261216-223021.dump` (48,639,125 bytes, sha256 `04781b6a0ebfa6c981afceb429c9108b8d493cbcf32acd23cfcf18df1bb440db`).
- Generated 7115 vectors and loaded them through a temporary table using the container superuser; no credential changes were made.
- Verification:

```text
missing_embeddings: 0
lib_scipal_self: indexable=7115 embedded=7115
GET /health with internal token -> HTTP 200
{"ok": true, "degraded": false, "embedding_coverage": 1.0, "indexable_units": 22624, "missing_embeddings": 0}
```
