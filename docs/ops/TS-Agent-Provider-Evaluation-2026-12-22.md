# TS Agent Provider Evaluation — 2026-12-22

> Status: local and DSH baselines recorded; TS Agent command not configured  
> Scope: `eval/code_rag_tasks.jsonl` on `eval/fixtures/tiny_py_repo`  
> Harness: `scripts/bench_ts_agent_providers.py`

## Results

| Provider | Cases | Success | Citation | Target scope | Mean latency (ms) | p95 latency (ms) | Mean tokens (est.) |
|---|---:|---:|---:|---:|---:|---:|---:|
| local_model | 3 | 1.0 | 1.0 | 1.0 | 1382.38 | 1650.74 | 127.67 |
| dsh | 3 | 1.0 | 1.0 | 1.0 | 20333.53 | 21390.90 | 127.33 |
| ts_agent | 0 | — | — | — | — | — | — |

Raw result files:

```text
eval/results/ts_agent_providers_local.json
eval/results/ts_agent_providers_dsh.json
```

## Notes

```text
local_model used the configured public DeepSeek endpoint via --allow-cloud
dsh used the installed DSH CLI with --profile acp
ts_agent needs SCIPAL_TS_AGENT_COMMAND and a Pi Agent bridge
tool_safety events are 0 because provider audit events were not wired into this run
reported_cost_usd is null; estimated_tokens is not a billing figure
```

The fixture's leading UTF-8 BOM was removed before the DSH rerun; the DSH
provider otherwise returned a valid proposal that the parameter parser could
not read as Python.

## Remaining work

Configure the TS Agent bridge command, rerun all three providers, and attach
provider-side audit/cost telemetry before treating T5 as complete.
