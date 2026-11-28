# HITL Retention

## Why

HITL decisions are responsibility records, not trace logs. They must not be
deleted by the 90-day trace retention.

## Storage

```text
agent_tasks
  state: queued / running / waiting_human / completed / failed / cancelled
  latest decision is mirrored in result_json

agent_task_decisions
  append-only decision history
  no FK cascade
  survives task deletion
```

Decision values:

```text
approve
reject
rerun
dispute
```

## Retention matrix

| Data | Store | Policy |
|---|---|---|
| claim / evidence / assessment | scipal_core | permanent |
| HITL decisions | scipal_core.agent_task_decisions | permanent |
| agent_tasks | scipal_core | no automatic purge yet |
| trace_events | scipal_trace | 90 days |
| task JSONL | logs/scheduler/tasks | 7 days |
| artifact ephemeral | scipal_artifacts | TTL / disposable |
| artifact private | scipal_artifacts | standard |
| artifact classified | scipal_artifacts | permanent |

## Rules

```text
1. Do not delete agent_task_decisions when cleaning agent_tasks.
2. Dispute reason is sensitive; keep it access-controlled, not in trace.
3. Trace retention must never be the only copy of a human decision.
4. If task archival is added later, decisions remain.
```

## Query

```powershell
python scripts/hitl_decisions.py --task task_...
```

Output is append-only, ordered by `created_at`.

## Boundary

```text
agent_tasks.result_json.last_human_decision = convenience/current state
agent_task_decisions = audit source of truth
```

These two must not be conflated.
