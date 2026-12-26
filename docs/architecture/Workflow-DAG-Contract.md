# Workflow DAG Contract (E5)

`services/runtime/orchestrator.py` extends the deterministic plugin DAG with
serializable nodes, retries, cache and idempotency.

## Node contract

```text
invocation_id
capability / plugin_id
payload
depends_on
execution_backend
timeout_seconds
retry_policy{max_attempts, backoff_seconds, max_backoff_seconds}
cache_key
idempotency_key
task_id / run_id / correlation_id
```

`PluginInvocation.from_dict()` / `to_dict()` and `dump_dag()` / `load_dag()`
allow the DAG to be serialized as JSON. `Orchestrator.run_dag()` accepts
either invocation objects or dictionaries.

## Retry semantics

```text
attempt 1
  -> failed/timeout and attempts remain
  -> sleep min(backoff * 2^(n-2), max_backoff)
  -> retry
```

Only `failed` and `timeout` are retried. Skipped or successful nodes are not
retried. `PluginResult.attempts` records the number of attempts.

## Cache and idempotency

```text
cache_key       -> reuse a successful result for the same key
idempotency_key -> reuse a successful result for the same idempotency key
```

Reused results are marked `cached=True`; failed results are not cached.
