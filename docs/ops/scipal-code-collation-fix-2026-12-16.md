# `scipal_code` collation version fix (2026-12-16)

> Scope: local `scipal_code` database (code RAG).
> Trigger: same PostgreSQL collation warning (recorded 2.41, container glibc 2.36).

## 1. Preconditions

- `scipal_code` had 0 active database connections at maintenance time.
- App containers remained healthy; code API process on port 5010 was not stopped.
- `GET http://127.0.0.1:5010/health` was already returning HTTP 500 before this maintenance; it remained 500 after. This needs a separate code API investigation and is not a collation warning symptom.

## 2. Backup

```text
G:\sciPal_deploy\backups\scipal_code_pre_reindex_20261216-212415.dump
size: 48,639,125 bytes
sha256: 35caa545dc589ca15e8bd0ad24e613aee501cd2ff89514763e4475bf3905a8f9
pg_restore entries: 125
```

## 3. Cleanup command and result

```sql
-- connected to scipal_code, as container superuser scipal
REINDEX DATABASE scipal_code;
ALTER DATABASE scipal_code REFRESH COLLATION VERSION;
```

```text
REINDEX
ALTER DATABASE
NOTICE: changing version from 2.41 to 2.36
scipal_code | 2.36
```

## 4. Verification

- `pg_database.datcollversion` for `scipal_code` is now 2.36.
- A fresh `psql` connection to `scipal_code` no longer emits the collation warning.
- Remaining work: `scipal_docs`, `scipal_artifacts`, `scipal_trace`, `scipal_rebuild` (and legacy/test/staging DBs as needed).
