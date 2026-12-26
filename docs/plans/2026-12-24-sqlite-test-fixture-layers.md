# SQLite Test Fixture Removal Plan

## Current state

After removing SQLite from production runtime, scripts, and `build_db`:

```text
tests SQLite files: 0
  tests/__init__.py + support: 0
  tests/test_*.py: 0
tests: 2877 (skipped=68)
```

The remaining work is test infrastructure, not application runtime.

## Layers

| Layer | Scope | Files | Removal strategy | Exit criteria | Status |
|---|---|---:|---|---|---|
| L1 | SQLite-only regression tests | 3 | Delete tests that only assert SQLite mirror/fallback/schema-cache behavior | No SQLite-only mirror tests remain | DONE |
| L2a | Task/run support stores | 2 | Replace ingest task store and experiment run store with in-memory implementations | No SQLite in task/run stores | DONE |
| L2b | Tenancy test provider | 2 | Replace `tenancy_sqlite` + schema helper with in-memory provider; remove SQLite audit bootstrap | `tests/__init__.py` has no direct `sqlite3`; tenancy support gone | DONE |
| L2c | Projects test provider | 1 | Replace projects SQLite support with an in-memory implementation | No SQLite in project support | DONE |
| L2d | Experiments support | 1 | Replace experiments SQLite support with an in-memory implementation | No SQLite in experiment support | DONE |
| L3a | Small repository doubles | 2 | Replace paper store and reference library with in-memory implementations | No SQLite in these doubles | DONE |
| L3b | Notes/review doubles | 2 | Replace notes and review repository doubles with in-memory implementations | No SQLite in these doubles | DONE |
| L3c | Protocol service double | 1 | Replace protocol service with in-memory implementation | No SQLite in protocol double | DONE |
| L3d | Claims/watch repository doubles | 2 | Retire SQLite-only suites; PostgreSQL claim/watch tests remain | No SQLite claims/watch test doubles | DONE |
| L4a | Citation-intent backfill fixture | 1 | Delete SQLite backfill test after production classifier tests remain | No SQLite citation-intent fixture | DONE |
| L4b | Review fixtures | 11 + 1 schema helper | Add PostgreSQL review tests, then delete SQLite review fixtures | Review fixture files have no `sqlite3` | DONE |
| L4c | Context fixtures | 2 | In-memory read connection for context tests | Context fixture files have no `sqlite3` | DONE |
| L5 | Remaining route fixtures | 6 | Remove SQLite seeds; use memory stores/fakes | All route fixture files have no `sqlite3` | DONE |
| L6 | Final SQLite test audit | 0 | Remove last SQLite seeds; extend `audit_sqlite.py` to tests/build_db | `sqlite3` imports/connections in tests = 0; repo-wide audit clean | DONE |

## L2/L3 dependency order

1. Remove the global injection in `tests/__init__.py` first; otherwise every test
   can still load SQLite indirectly.
2. Replace service doubles in this order:

```text
tenancy_sqlite + tenancy_sqlite_schema
experiments_sqlite + experiments_runs_sqlite
ingest_tasks_sqlite
projects_sqlite
```

3. Replace the seven top-level repository doubles:

```text
support_sqlite_claims
support_sqlite_notes
support_sqlite_paper_store
support_sqlite_protocol_service
support_sqlite_reference_library
support_sqlite_review_repository
support_sqlite_watch_repo
```

## L4/L5 strategy

- Prefer dependency-injected in-memory doubles for route and service tests.
- Keep PostgreSQL tests for SQL semantics, transactions, isolation, and schema.
- Delete SQLite-only tests when a PostgreSQL test already covers the behavior.
- Do not replace SQL-semantic tests with mocks.

## Verification

Every layer must pass:

```text
scripts/local_merge_gate.py
```

The final layer must additionally report:

```text
git grep -l sqlite3 -- tests
# no matches
```
