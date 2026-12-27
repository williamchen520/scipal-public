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
Priority `0` (highest) is preserved when quota rows are loaded.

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

`ProjectQuotaRegistry` remains the in-memory policy helper for tests and
callers that inject quotas. Production persistence is provided by
`PostgresProjectQuotaStore`:

```text
deploy/sql/147_project_quotas.sql  project_quotas
PostgresProjectQuotaStore
  set_quota/get_quota/list_quotas/delete_quota/counts
  admission_in_transaction/record_admission
ProjectQuotaService.admission(...)
```

The task API accepts an optional `project_id`. When supplied, task creation
calls the persistent admission service before inserting `agent_tasks`:

```text
admit  -> create queued task with effective priority
queue  -> create queued task; quota_admission is recorded in input_json
reject -> HTTP 429 project_queue_quota_exceeded; no task is inserted
```

Admission and queue state are counted from existing `agent_tasks` rows whose
`input_json.project_id` matches the project.
`deploy/sql/148_agent_tasks_project_index.sql` adds a partial index on the
project expression, status and type for queued/running rows.

Admission runs in the same transaction as the task insert. A per-project
PostgreSQL advisory transaction lock serializes count -> admission -> insert, so
concurrent requests cannot both pass a full quota. Idempotency lookup happens
before admission: replaying an existing key returns the original task instead
of consuming quota or being rejected. If two new requests with the same key
race, the insert uses `ON CONFLICT (idempotency_key) DO NOTHING`; the losing
transaction rolls back its admission audit and returns the existing task.

### Configuration CLI

```powershell
python scripts\project_quota.py set `
  --project p1 --max-queued 10 --max-running 4 --priority 5 `
  --task-type-limit paper_analysis=3 --actor ops
python scripts\project_quota.py show --project p1
python scripts\project_quota.py list
python scripts\project_quota.py delete --project p1 --actor ops
```

`show` exits non-zero when no quota row exists. A quota row with
`max_queued=0` / `max_running=0` means unlimited for that dimension.
`set` updates only supplied fields and preserves the existing project values;
use `--clear-task-type-limits` to reset task-type limits.
Deleting a quota makes the project unlimited for all quota dimensions.
The service-level `ProjectQuotaService.admission()` also uses the transactional
store path when available, and count queries aggregate by status/type in SQL.

## Scheduler integration

The agent-task API accepts `priority` (`high` / `normal` / `low` / 0..9) and
stores it in the task input payload. `services/scheduler/worker.claim()`
orders queued tasks by that priority (falling back to 5), then `created_at`.
Claiming also re-checks project max-running and task-type running limits under
a claim advisory lock, so tasks queued for capacity wait instead of exceeding
the running quota.
Quota configuration and admission decisions are written through the existing
governance audit path (`project.quota.set`, `project.admission`).
Priority resolution uses the top-level task `priority`, then falls back to
`input.priority`; aliases are normalized before storage, so admission and
worker ordering see the same effective priority.
