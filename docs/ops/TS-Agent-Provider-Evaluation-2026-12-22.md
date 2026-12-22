# TS Agent Provider Evaluation — 2026-12-22

> Status: T5 baseline complete; provider safety/cost telemetry not available  
> Scope: `eval/code_rag_tasks.jsonl` on `eval/fixtures/tiny_py_repo`  
> Harness: `scripts/bench_ts_agent_providers.py`

## Results

| Provider | Cases | Proposal success | Citation | Target scope | Test pass | Mean latency (ms) | Tool safety events | Cost USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| local_model | 3 | 1.0 | 1.0 | 1.0 | 0.0 | 1541.20 | 0 | not reported |
| dsh | 3 | 1.0 | 1.0 | 1.0 | 0.6667 | 22716.21 | 0 | not reported |
| ts_agent | 3 | 1.0 | 1.0 | 1.0 | 0.6667 | 9302.75 | 0 | not reported |

Raw result files:

```text
eval/results/ts_agent_providers_local.json
eval/results/ts_agent_providers_dsh.json
eval/results/ts_agent_providers_ts_agent.json
eval/results/ts_agent_providers_executed.json
```

## Notes

```text
local_model used the configured public DeepSeek endpoint via --allow-cloud
dsh used the installed DSH CLI with --profile acp
ts_agent used Pi SDK bridge: node packages/pi-scipal-context/bridge.mjs
the executed run applied proposals over a fresh copy of the fixture repo
and ran the task's unittest module inside the SciPal Docker sandbox
local_model's executed run failed all three tests; a representative failure
  was replacing src/mathmod.py without preserving sub(), causing AttributeError
tool_safety events are 0 because provider audit events were not wired into this run
reported_cost_usd is null; estimated_tokens is not a billing figure
```

The fixture's leading UTF-8 BOM was removed before the DSH rerun; the DSH
provider otherwise returned a valid proposal that the parameter parser could
not read as Python.

## Conclusion

The three-provider proposal, latency and sandbox-test baseline is recorded.
Provider-side audit/cost telemetry is still unavailable, so the safety/cost
columns are explicit placeholders rather than production measurements.
