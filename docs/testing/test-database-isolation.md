# Test Database Isolation — T4

## Policy

Environment-suite runs must use test databases with a clear `test` name. The
strict guard rejects:

```text
production databases
staging/dev-only names for an isolated env run
missing required test DSNs
```

Required base DSNs:

```text
SCIPAL_PG_DSN
SCIPAL_CORE_DSN
SCIPAL_PG_CORPUS_DSN
```

Admin DSN fallback order:

```text
SCIPAL_TEST_ADMIN_DSN
SCIPAL_PG_ADMIN_DSN
SCIPAL_PG_OWNER_DSN
SCIPAL_PG_DSN
```

The admin account needs `CREATEDB`. The admin DSN must target a maintenance
database such as `postgres`, not one of the base databases being cloned.

## Per-run isolation

For each env-suite run the runner creates one cloned database per worker shard:

```text
<base>_<run-token>_<shard-index>
```

The clone preserves the base test database schema and fixtures. The runner
rewrites all matching test DSN keys to the clone, runs the worker, and drops the
clone in a `finally` path.

Example:

```text
scipal_test_core
  -> scipal_test_core_runabc_1
  -> scipal_test_core_runabc_2

scipal_test_corpus
  -> scipal_test_corpus_runabc_1
  -> scipal_test_corpus_runabc_2
```

Two shards therefore do not share mutable database state.

## Runner behavior

```bash
python scripts/run_tests.py \
  --suite env \
  --env-file deploy/.env.test \
  --workers 2
```

`--suite env*` now requires an admin DSN and a strict test database env. It
fails with a configuration error rather than running against a shared or
staging database.

## Limits

```text
the admin account must have CREATEDB
the base database must not accept new connections while being cloned
clones are dropped after the run; --keep is intentionally not provided
```
