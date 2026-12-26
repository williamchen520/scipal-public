# Refactor: E9 Project-level Quota and Queue Priority

[OVERWRITE_ALLOW]

## Why

Tenant lifecycle quotas covered artifacts and tenant concurrent runs, but
there was no project-scoped admission policy or queue-priority contract.

## Implementation

```text
services/scheduler/project_quota.py
  ProjectQuota / ProjectAdmissionDecision
  admit()
  order_queue() / select_next()
  ProjectQuotaRegistry with audit events

routes/agent_tasks.py
  accepts validated priority on task creation

services/scheduler/worker.py
  claim ordering by stored priority then created_at

tests/test_tenant_lifecycle.py
  priority parsing/order
  queue/running/task-type limits and reject/queue actions
  quota config and admission audit
```

## Compatibility

```text
default priority is 5
max_queued/max_running 0 means unlimited
existing task creation payloads remain valid
```
