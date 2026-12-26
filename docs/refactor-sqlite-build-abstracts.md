# Refactor: remove legacy abstracts and geometry SQLite paths

[OVERWRITE_ALLOW]

## Why

Abstracts already live in PostgreSQL. `build_abstracts_db.py` only builds a
legacy SQLite database; `generate_postgres_schema.py` only reads a SQLite
schema; sentence geometry's DB writer is unused by production.

## Impact

```text
deleted build_abstracts_db.py
deleted build_db/build_abstracts_db.py
deleted build_db/generate_postgres_schema.py
build_db/sentence_geometry.py keeps pure parsing helpers only
scripts/build_project_release.py no longer packages build_abstracts_db.py
```

## Verification

```text
tests.test_structure_v2: 6 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
