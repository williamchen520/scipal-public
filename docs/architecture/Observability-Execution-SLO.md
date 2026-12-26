# Execution Metrics, SLO and Trace Correlation (E4)

`services/observability/execution_metrics.py` records execution observations
from plugin/workflow code and exposes metrics and SLO evaluation.

## Event fields

```text
ts / kind / status / duration_ms
task_id / run_id / plugin_id / workspace_id
trace_id
resource{cpu_seconds, gpu_seconds, memory_mb, ...}
attributes
```

`SCIPAL_EXECUTION_METRICS_PATH` optionally persists observations as JSONL.

## Metrics

```text
total / succeeded / failed / cancelled
success_rate / failure_rate
latency_ms{p50, p95, p99, max}
by_kind
resources
```

## SLO evaluation

```text
SCIPAL_SLO_EXECUTION_SUCCESS_RATE   default 0.99
SCIPAL_SLO_EXECUTION_P95_MS         default 5000
```

`evaluate_slos()` returns `ok`, `target`, `actual`, and `insufficient_data`.
`execution_alerts()` returns `execution_slo` warning entries for breached
SLOs. Empty workloads report insufficient data instead of false failures.

## Trace propagation

`tracing.span()` now accepts optional `task_id` and `run_id` and emits
`current_trace_id()`/`current_span_id()` helpers. The deterministic plugin DAG
orchestrator copies contextvars into its worker thread so plugin spans and
metrics inherit the parent trace and task/run correlation. `PluginRunner`
records one `kind=plugin` execution metric per run.
