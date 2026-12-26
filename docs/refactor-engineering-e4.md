# Refactor: E4 Execution Metrics, SLO and Cross-Plugin Trace

[OVERWRITE_ALLOW]

## Why

Tracing covered route/DB spans and policy metrics covered authorization
decisions, but there was no common execution metric/SLO surface, no trace
correlation fields for task/run in span events, and no context propagation
across orchestrator workers.

## Implementation

```text
services/observability/execution_metrics.py
  unified execution observations
  latency percentiles, status/kind/resource metrics
  JSONL persistence option
  SLO evaluation and execution_alerts()

services/observability/tracing.py
  current_trace_id/current_span_id
  span task_id/run_id fields

services/runtime/orchestrator.py
  copy_context into plugin worker thread

services/plugins/runner.py
  record kind=plugin execution metrics

tests/test_tracing.py
tests/test_plugin_infra.py
```

## Boundaries

```text
metrics are additive and best effort
metrics/trace failures never break execution
existing route/DB trace events remain unchanged
```
