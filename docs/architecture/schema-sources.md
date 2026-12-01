# Schema Sources

Last updated: 2026-12-01 (work order 4, H5).

This file records the single source of truth for each PostgreSQL schema.
It replaces the previous situation where four files all claimed to define
`papers` and `sentences`.

## Canonical sources

| Schema | Canonical file | Applied by |
|---|---|---|
| `public` core | `deploy/sql/scipal_core_schema.sql` | `scripts/apply_pg_migration.py`, `deploy/migrations.lock.json` |
| `public` corpus (`papers`, `sentences`) | `deploy/sql/scipal_corpus_schema.sql` | migration lock |
| `claims` views | `deploy/sql/082_claims_schema_views.sql` | migration lock |
| `code_rag` | `code_rag/schema.sql` | code DB bootstrap |
| `bio_viz` | `bio_viz/schema.sql` | bio_viz bootstrap |

`deploy/sql/*.sql` is the only migration chain for the core database.
Any table in `public` must be defined or altered in one of these two files,
not in a second file that also creates `papers` or `sentences`.

## Archived definitions

These files are kept for historical reference only. They must not be used
to initialize a new database and must not gain new tables:

- `build_db/postgres_schema_v2.sql` — superseded by `deploy/sql/scipal_core_schema.sql`.
- `database/init_db.py` — legacy SQLite bootstrap, superseded by PostgreSQL.
- `build_db/claim_pilot_schema.py` — legacy claim pilot schema; the live
  claim tables come from the migration chain.

Archived files carry an `ARCHIVED` header naming the canonical source.

## SQLite runtime

Production and integration tests use PostgreSQL. The SQLite path in
`database/init_db.py` is not a supported runtime and must not be invoked
by application startup. `install_sqlite_guard()` remains the guard that
turns accidental SQLite use into a clear error.

The 13 legacy SQLite tables are not migrated to SQLite. Their PostgreSQL
equivalents are the canonical tables listed above. If a local SQLite file
is needed for a one-off script, it must use `database/init_db_legacy.py`
or an explicit fixture, not the application startup path.

## Duplicate `papers` / `sentences`

Before this decision, both `build_db/postgres_schema_v2.sql` and
`deploy/sql/scipal_core_schema.sql` contained `CREATE TABLE papers` and
`CREATE TABLE sentences`. After this decision:

- `deploy/sql/scipal_core_schema.sql` is authoritative.
- `build_db/postgres_schema_v2.sql` is archived and must not be applied.
- `database/init_db.py` is archived and must not be imported by startup.

The duplicate definitions are intentionally left in place with archive
headers for one release, so that existing scripts fail visibly rather than
silently creating a second schema. A later cleanup can delete them.
