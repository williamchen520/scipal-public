# Refactor: T3 test resource control

[OVERWRITE_ALLOW]

## Why

T2 introduced worker/shard/lock primitives, but the full gate still lacked an
exclusive run boundary, worker caps, and isolated Docker/PG resource names.

## Implementation

```text
scripts/test_resources.py
  worker caps from CPU and optional memory budget
  perf-eval serial cap
  exclusive lock with holder metadata
  test run ids and Docker project/container names
  ephemeral TCP port allocation

scripts/local_merge_gate.py
  acquires artifacts/full-gate.lock for the full gate

scripts/run_tests.py
  resolves worker budget
  sets test run / Docker project environment
  uses ExclusiveLock

scripts/local_pg_e2e.py
  unique container and label by default
  ephemeral port by default

tests/test_nextflow_e2e.py
  unique container and project label
```

## Verification

```text
worker cap unit=4, perf-eval=1
workers=99 fails with resource cap error
lock collision reports holder metadata
workers=2 shard smoke passes
```
