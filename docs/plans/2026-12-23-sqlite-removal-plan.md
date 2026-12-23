# SQLite Removal Plan

> Date: 2026-12-23  
> Decision: remove SQLite from SciPal, including legacy fallbacks  
> Status: active

## Decision

Scientific state, evidence and execution are PostgreSQL-backed. SQLite is
not a supported alternate runtime and no compatibility fallback is retained.

```text
target: zero sqlite3 imports in production and scripts
target: zero sqlite3.connect call sites
target: no sqlite_script_allowlist exemption
target: no PG<->SQLite compatibility shim
```

## Work plan

| ID | Work item | Output | Acceptance | Priority | Status |
|---|---|---|---|---|---|
| S0 | SQLite inventory + tiered allowlist | tiered `sqlite_script_allowlist.txt` + checker | 35 scripts classified; no unregistered scripts | P0 | DONE |
| S1 | Remove core runtime SQLite fallback | `HybridSearch`, search ingest, review/tenancy legacy paths | no core `sqlite3.connect`; PG required; fail fast | P0 | IN PROGRESS: HybridSearch fallback removed; remaining core paths pending |
| S2 | Remove SQLite from active scripts | migrate active scripts to PostgreSQL | active scripts no sqlite3 | P0 | PENDING |
| S3 | Migrate or archive legacy/backfill scripts | PG rewrite or explicit deletion | only reviewed obsolete scripts remain, then delete | P1 | PENDING |
| S4 | Remove compatibility shim and allowlist | delete SQLite allowlist/guard exceptions | zero sqlite3 imports/calls; gate fails on any new use | P0 | PENDING |
| S5 | Final verification | full local gate + repo grep | `local_merge_gate.py` pass; zero SQLite runtime references | P0 | PENDING |

## S1 core targets

```text
services/search/hybrid_search.py
  remove SQLite/Chroma fallback; require pgvector and fail fast otherwise

services/search/ingest.py
  remove SQLite ingest writer

services/review/*
  remove sqlite3.Connection APIs or move to PG-backed boundary

services/tenancy/*
  remove SQLite-only schema helpers

services/db/pg_sqlite_compat.py
  remove compatibility shim after callers are migrated
```

## S2/S3 script policy

Every allowlisted script gets a tier:

```text
operations       still needed; migrate first
legacy-audit     verify current need; migrate or archive
one-shot-backfill  run if needed, then delete
comparison       migrate to PG or archive
```

No new SQLite script is allowed. A tier is a migration queue, not an exception
for keeping SQLite.

## Hard rule

```text
No "fallback" may silently choose SQLite when PostgreSQL is unavailable.
A missing PostgreSQL configuration must fail with an explicit error.
```

## S0 result

```text
operations:        7
legacy-audit:     15
one-shot-backfill: 13
total:            35
```

## S1.1 HybridSearch fallback removal

```text
services/search/hybrid_search.py
  SCIPAL_VECTOR_BACKEND must be pgvector/pg_vec/postgres
  missing backend raises RuntimeError instead of opening SQLite/Chroma

tests/test_hybrid_pg_fallback.py
  asserts fail-fast behavior
```
