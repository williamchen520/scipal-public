# Refactor: E6 Unified Error Taxonomy and Recovery Boundary

[OVERWRITE_ALLOW]

## Why

Worker retry classification and incident classification used different error
labels and there was no single transient/recoverable/fatal decision surface.

## Implementation

```text
services/runtime/error_taxonomy.py
  ErrorClassification
  classify_exception()
  classify_error_code()
  should_retry()

services/scheduler/retry.py
  legacy classify_task_error delegates to taxonomy

services/runtime/run_worker.py
  retry/failure events include error_category and recovery_action

tests/test_scheduler_worker.py
  transient/recoverable/fatal exception mapping
  code mapping and recovery boundaries
```

## Compatibility

```text
legacy worker error_class values remain unchanged
only transient errors are auto-retried
recoverable errors require user/config/code correction
fatal/unknown errors block or require manual review
```
