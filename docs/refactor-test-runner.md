# Refactor: T2 test runner options

[OVERWRITE_ALLOW]

## Why

The full local gate runs 2793 default tests sequentially and had no suite,
shard, worker, timeout, or exclusive-run control. T2 establishes those runner
primitives so later resource-management stages can use one execution path.

## Implementation

```text
scripts/run_tests.py
  suite selection
  env-file loading
  worker/shard orchestration
  per-worker timeout
  exclusive lock
  merged per-test results

scripts/test_runner_worker.py
  process-isolated discovery, suite filtering and shard execution

docs/testing/test-runner.md
  command semantics and exit behavior
```

## Compatibility

The existing `_parse_verbose` helper remains importable for flaky-report tests.
Default command behavior remains `--suite unit --workers 1`.
