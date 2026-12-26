# Project-level Quota and Queue Priority (E9)

`services/scheduler/project_quota.py` defines project admission and priority
policy.

## Quota model

```text
project_id
max_queued
max_running
priority (0 highest .. 9 lowest; high=0, normal=5, low=9)
task_type_limits{task_type: max_running}
```

`max_* = 0` means unlimited for that dimension.

## Admission decisions

```text
admit  -> allowed, admit
queue  -> running/task-type quota exceeded; task stays queued
reject -> queued quota exceeded
```

Events:

```text
project.quota.set
project.admission
```

`ProjectQuotaRegistry` stores quotas, emits events to the supplied audit sink,
and orders tasks by effective priority then arrival time/task id.

## Scheduler integration

The agent-task API accepts `priority` (`high` / `normal` / `low` / 0..9) and
stores it in the task input payload. `services/scheduler/worker.claim()`
orders queued tasks by that priority (falling back to 5), then `created_at`.
The quota policy is storage-agnostic and can be wired to the same audit sink
used by governance; explicit over-limit decisions are auditable.
