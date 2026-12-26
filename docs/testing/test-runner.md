# Test Runner — T2

## Commands

```bash
python scripts/run_tests.py --suite unit
python scripts/run_tests.py --suite env --env-file <test.env>
python scripts/run_tests.py --suite unit --workers 4
python scripts/run_tests.py --suite unit --shard 1/4
python scripts/run_tests.py --suite unit --timeout 1800
python scripts/run_tests.py --suite unit --lock
```

## Flags

```text
--suite       unit|unit-default|all|env|env-pg|env-runtime|env-os|e2e|perf-eval
--modules     comma-separated test module names (fast path)
--env-file    load environment before discovery
--workers     number of process shards (default 1)
--shard       INDEX/TOTAL for one shard
--timeout     per-worker timeout in seconds (0 disables)
--lock        exclusive lock at artifacts/test-run.lock
--lock-path   override lock path
```

## Semantics

```text
unit          default discovery, preserving the existing 2892 default tests
all           same discovery as unit; future suite-wide mode
env           only env_gated test IDs from tests/test_suites.json
env-*         only IDs assigned to that environment family
```

`--suite env*` requires an explicit `--env-file`. Without it, the runner exits
with a configuration error instead of silently running zero tests.

`--shard` and `--workers > 1` cannot be combined. External shard execution is
`--shard`; local parallel execution is `--workers`.

Each worker discovers and runs one shard in its own process. Results are merged
by test ID and sorted before writing `--results`.

## Exit behavior

```text
0   all selected workers passed
1   test failure, worker failure, or timeout
2   configuration error (env file, shard, no tests)
3   lock already held
```

The duration artifact preserves the existing fields and adds:

```text
suite
workers
shard
workers_detail
tests_run
tests_skipped
```

## T2 smoke verification

```text
unit / workers=1 / pattern test_authorization_policy.py: 10 tests
unit / workers=2 / same pattern: 10 tests
env without env file: configuration error
existing lock: lock error
timeout: status=fail
```
