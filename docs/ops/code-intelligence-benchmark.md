# Code Intelligence Benchmark (C10)

`scripts/bench_code_intelligence.py` runs deterministic package-level golden
tasks over the C0-C6 stack.

```powershell
python scripts/bench_code_intelligence.py --output artifacts/code-intelligence-benchmark.json
```

## Golden tasks

```text
package_understanding
  profile public API + callers + tests + bounded context
split_refactor
  split/move plan with shim, import rewrites and tested impact
api_upgrade
  compatible vs breaking API verdicts
```

Fixtures and expectations: `eval/code_intelligence/golden_tasks.json`.

## Metrics

```text
case_pass_rate
api_compatibility_rate
test_pass_rate
mean_latency_ms
mean_tokens_est
human_review_seconds   (optional --human-review-seconds)
```

The automated run measures deterministic correctness, latency and estimated
context tokens; human review time is supplied by the caller when available.
