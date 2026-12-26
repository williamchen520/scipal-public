# Test Database Isolation

## Why

The full unittest suite must not run against the production DSN:

```text
scipal_core
scipal_rebuild
scipal_trace
```

If it does, tests read real claims/corpus rows and can pass or fail for the
wrong reason.

## Guard

`scripts/run_tests.py` can load a dedicated env file and refuse production
databases:

```powershell
python scripts/run_tests.py `
  --env-file deploy/.env.test `
  --require-test-db
```

The guard requires:

```text
SCIPAL_PG_DSN
SCIPAL_CORE_DSN
SCIPAL_PG_CORPUS_DSN
```

and rejects:

```text
scipal_core
scipal_rebuild
scipal_code
scipal_docs
scipal_trace
```

Database names must contain `test`, `dev`, or `staging`.

## T4 environment-suite isolation

`--suite env*` uses the stricter T4 path. It requires a `*test*` database name,
rejects production DSNs, and clones each test database per run/shard. The
runner cleans clones in a `finally` path. See
`docs/testing/test-database-isolation.md`.

The admin account is selected from `SCIPAL_TEST_ADMIN_DSN`,
`SCIPAL_PG_ADMIN_DSN`, `SCIPAL_PG_OWNER_DSN`, or `SCIPAL_PG_DSN` and needs
`CREATEDB`.

## Setup

1. Create empty test databases, never copies of production:

```bash
createdb scipal_test_core
createdb scipal_test_corpus
```

2. Apply the migration files in `deploy/sql/` in order.

3. Copy the template:

```powershell
Copy-Item deploy/.env.test.example deploy/.env.test
```

4. Fill the real local test DSNs. `deploy/.env.test` is gitignored.

5. Run:

```powershell
python scripts/run_tests.py `
  --env-file deploy/.env.test `
  --require-test-db
```

## Exit codes

```text
0  tests passed
1  test failure
2  env guard rejected the DSN
```

## Rule

```text
CI may use its own provisioned test env.
Local full tests must use deploy/.env.test.
Never point the full suite at production "just this once".
```
