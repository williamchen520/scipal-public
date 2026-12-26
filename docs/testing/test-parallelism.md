# Test Parallelism — T8

## Method

Full default suite, same working tree, same test selection:

```bash
python scripts/run_tests.py --suite unit --workers 1 \
  --results artifacts/t8-w1-results.json \
  --output artifacts/t8-w1-duration.json

python scripts/run_tests.py --suite unit --workers 4 \
  --results artifacts/t8-w4-results.json \
  --output artifacts/t8-w4-duration.json
```

Measured at commit `e39ff0bd`.

## Result

| Workers | Duration | Tests | Skipped | Result |
|---:|---:|---:|---:|---|
| 1 | 358.892s | 2798 | 0 | pass |
| 4 | 409.958s | 2798 | 0 | pass |

Result comparison:

```text
test IDs serial          2798
test IDs parallel        2798
IDs only serial            0
IDs only parallel          0
status differences         0
```

## Conclusion

Parallel execution was **slower** at 4 workers on the current test layout.
Per-worker discovery cost dominates the gain, and the suite contains
repository-wide audit/smoke tests that do not scale linearly.

Decision:

```text
keep default workers = 1
keep --workers as explicit opt-in
do not enable parallel full gates by default
```

Parallelization can be revisited after discovery cost is reduced or tests are
grouped by resource class. The T8 benchmark is recorded in
`reports/test-parallel-benchmark.json`.
