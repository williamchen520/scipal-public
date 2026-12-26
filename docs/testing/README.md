# Test Run Handbook

## Canonical entry points

| Use | Command |
|---|---|
| Default unit suite | `python scripts/run_tests.py --suite unit` |
| Full merge gate | `python scripts/local_merge_gate.py` |
| Explicit env suite | `python scripts/run_env_tests.py --suite env --env-file <test.env>` |
| Affected tests | `python scripts/select_tests.py --base github/dev --run` |
| Local test lock | `python scripts/run_tests.py --suite unit --lock` |
| Observability only | `python scripts/test_observability.py --write-history` |

The canonical runner is `scripts/run_tests.py`. `run_env_tests.py` and
`select_tests.py` delegate to it. `run_tests_guarded.py` is only a stop-loss
wrapper around the canonical runner. `run_tests.sh` was removed in T9.

## Suites

| Suite | Meaning | Gate |
|---|---|---|
| `unit-default` / `unit` | Default regression suite | local full gate |
| `env-pg` | PostgreSQL / test database integration | explicit env run |
| `env-runtime` | Runtime/model/local fixture dependency | explicit env run |
| `env-os` | OS privilege/filesystem dependency | explicit env run |
| `e2e` | Docker/Nextflow/browser end-to-end | explicit env run |
| `perf-eval` | Performance/evaluation | explicit serial run |

Default suite remains `skipped=0`. Environment tests are explicit, not silently
skipped. The manifest is `tests/test_suites.json`.

## Resources

```text
worker cap: min(4, max(1, cpu_count // 2))
default workers: 1 (parallel benchmark did not outperform serial)
perf-eval worker cap: 1
```

```text
full-gate lock: artifacts/full-gate.lock
test-run lock:  artifacts/test-run.lock
worker output:  artifacts/test-run.log
history:        reports/test-history.jsonl
slow report:    reports/slow-tests.json
flaky report:   reports/flaky-tests.json
```

The full gate is exclusive per checkout. A held lock fails rather than
overwriting another run.

## Environment suites and databases

Environment execution requires `--env-file`, strict `*test*` database names,
and an admin DSN that points at a maintenance database. T4 clones each test
database per run/shard and drops clones in a `finally` path.

```bash
python scripts/run_env_tests.py --list --suite env
python scripts/run_env_tests.py \
  --suite env --env-file deploy/.env.test --workers 2
```

## Failure handling

```text
no automatic retry
flaky candidates are reported from history, not hidden
test failure keeps worker log and per-test durations
configuration errors return code 2
lock conflicts return code 3
timeouts mark the worker timed out and leave result evidence
```

Do not delete or skip a failing test to make a gate green. Fix it, explicitly
classify environment dependence, or document a reviewed exception.

## Rule of thumb

```text
local iteration: affected tests / fast path
before merge:    full local_merge_gate
environment:     explicit run_env_tests with isolated database
```

## Detailed references

```text
docs/testing/ENVIRONMENT-GATED-TESTS.md
docs/testing/test-execution-baseline.md
docs/testing/test-suite-taxonomy.md
docs/testing/test-runner.md
docs/testing/test-resources.md
docs/testing/test-database-isolation.md
docs/testing/test-environment-suite.md
docs/testing/test-observability.md
docs/testing/test-fast-path.md
docs/testing/test-parallelism.md
```
