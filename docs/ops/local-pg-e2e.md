# Local PostgreSQL 16 E2E

`scripts/local_pg_e2e.py` starts an ephemeral `pgvector/pgvector:pg16`
container, applies the base schema and the code/memory E2E migrations, runs
the PostgreSQL E2E tests, and removes the container.

## Run

```powershell
python scripts/local_pg_e2e.py
```

Keep the container for debugging:

```powershell
python scripts/local_pg_e2e.py --keep
```

Run selected test targets:

```powershell
python scripts/local_pg_e2e.py `
  --tests tests.test_code_capability_e2e_pg
```

## What it does

```text
docker run pgvector/pgvector:pg16
wait for pg_isready
create scipal_core_app / scipal_core_reader
apply deploy/sql/scipal_core_schema.sql
apply code capability + audit + approval + memory migrations
add core-only audit correlation columns
run unittest E2E targets
docker rm -f unless --keep
```

## Default tests

```text
tests.test_code_capability_e2e_pg
tests.test_parameter_memory_e2e_pg
```

## Boundary

The local base schema is core-only. The full 145-file migration chain is not
sufficient for every corpus/rag table; this runner applies the explicit E2E
subset needed by the code capability and parameter memory tests. GitHub
Actions and the general test database stay separate concerns.
