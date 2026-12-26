# Refactor: E5 Generic Workflow DAG and Retry Semantics

[OVERWRITE_ALLOW]

## Why

The plugin orchestrator already had deterministic topological execution and
timeouts, but nodes had no serializable retry/cache/idempotency contract.

## Implementation

```text
services/runtime/orchestrator.py
  RetryPolicy
  PluginInvocation serialization
  dump_dag/load_dag
  run_dag accepts serialized dict nodes
  retry with bounded exponential backoff
  cache_key + idempotency_key successful-result reuse
  PluginResult.attempts/cached

tests/test_runtime_orchestrator.py
  retry success and exhaustion
  cache reuse
  idempotency reuse
  JSON roundtrip
```

## Compatibility

```text
existing PluginInvocation positional construction remains valid
default RetryPolicy max_attempts=1 preserves current single-attempt behavior
dependencies/timeout/skip semantics unchanged
```
