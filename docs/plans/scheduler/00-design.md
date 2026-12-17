# SciPal Orchestrator — Durable Task Scheduler Design

> Status: APPROVED DESIGN; Q1–Q7 resolved.
> Scope: single-user first, PostgreSQL task state, one worker.
> This document does not implement code.

## 1. Goal

Add a durable task execution layer to SciPal. The SciPal Orchestrator owns
runtime task orchestration; DSH is a build-time coding tool, not a runtime
dependency.

```text
SciPal Orchestrator = runtime orchestration and task submission
SciPal API = task creation/read/cancel
Worker     = execution
PostgreSQL = task state and evidence metadata
CodeRAG    = code execution sandbox
HITL       = SDD approvals + research adjudication
```

## 2. Current state

```text
SciPal Orchestrator -> SciPal HTTP/MCP
SciPal ingestion/evidence services exist
No durable task table for agent runs
No single worker
No code execution sandbox at the task layer
Runtime traces are JSONL
```

## 3. Non-goals

```text
not a multi-tenant control plane
not a multi-agent market
not an autonomous research system
not a second runtime orchestrator; SciPal Orchestrator remains the task caller
not a full function-call execution engine
```

## 4. Components

```text
SciPal Orchestrator
  -> POST /api/agent-tasks
  -> GET /api/tasks/<id>
  -> POST /api/agent-tasks/<id>/cancel
  -> display status + evidence

SciPal API
  -> validate mode/type
  -> create task row
  -> enqueue
  -> return task_id

Worker
  -> claim queued task
  -> heartbeat
  -> execute
  -> write result/evidence refs
  -> complete/fail

PostgreSQL
  -> task state
  -> run/evidence links

CodeRAG sandbox
  -> execute code tasks only
  -> artifacts, logs, exit code

HITL
  -> waiting_human
  -> approve/reject/rerun
```

## 5. Task contract

```json
{
  "task_id": "task_...",
  "run_id": "run_...",
  "mode": "research|engineering",
  "type": "literature_review|paper_analysis|code_rag|evidence_check",
  "input": {},
  "status": "queued",
  "created_by": "user_...",
  "created_at": "ISO-8601",
  "idempotency_key": "optional",
  "timeout_seconds": 3600
}
```

Rules:

```text
task_id is stable
run_id is per attempt
input is JSON, no raw secrets
mode determines tool allowlist
idempotency_key prevents duplicate submission
```

## 6. State machine

```text
queued
  -> running
  -> waiting_human
  -> completed
  -> failed
  -> cancelled
```

Allowed transitions:

```text
queued -> running | cancelled
running -> waiting_human | completed | failed | cancelled
waiting_human -> running | failed | cancelled
completed/failed/cancelled = terminal
```

Rules:

```text
only worker may transition running
only API may create/cancel
waiting_human requires a human decision record
terminal tasks are immutable
```

## 7. Task table (proposed)

```text
tasks
  task_id          text primary key
  run_id           text
  mode             text
  type             text
  status           text
  input_json       jsonb
  result_json      jsonb
  error_code       text
  error_message    text
  idempotency_key  text unique
  created_by       text
  claimed_by       text
  lease_until      timestamptz
  attempts         int
  created_at       timestamptz
  updated_at       timestamptz
```

Indexes:

```text
(status, created_at)
(idempotency_key)
(lease_until)
```

No schema is created until approved.

## 8. Worker protocol

Claim:

```sql
UPDATE tasks
SET status='running', claimed_by=%s, lease_until=now()+interval '60 seconds',
    attempts=attempts+1, updated_at=now()
WHERE task_id = (
  SELECT task_id FROM tasks
  WHERE status='queued' AND (lease_until IS NULL OR lease_until < now())
  ORDER BY created_at
  FOR UPDATE SKIP LOCKED
  LIMIT 1
)
RETURNING *;
```

Heartbeat:

```text
every 20s while running
extend lease_until by 60s
if lease expires -> another worker may reclaim
```

Retry:

```text
max_attempts = 3
backoff 5s/30s/120s
failed after max attempts
no retry for validation errors
```

## 9. API contract

```text
POST /api/agent-tasks
  body: mode, type, input, idempotency_key, timeout_seconds
  201: task_id, status

GET /api/tasks/<id>
  200: task contract + result/error + evidence_ids

POST /api/agent-tasks/<id>/cancel
  200: cancelled only if queued/waiting_human/running with cooperative cancel
```

These routes do not exist yet; adding them requires ARCHITECTURE approval.

## 10. Mode enforcement

```text
research:
  allowed: RAG, evidence, paper, claims
  forbidden: shell, arbitrary DB, code execution

engineering:
  allowed: codeRAG sandbox, tests, filesystem within workspace
  forbidden: writing claim_evidence/adjudications
```

Mode is set by the caller and validated by the API; it cannot be changed by
the worker.

## 11. Code execution

```text
CodeRAG owns the sandbox.
DSH may review generated code as a build-time tool, but has no runtime
write/execute authority.
```

Sandbox requirements:

```text
container
no host secrets
CPU/memory/time limits
no arbitrary network by default
artifacts persisted
stdout/stderr captured
exit code recorded
```

## 12. HITL

Waiting states:

```text
engineering: approval for architecture/merge/high-risk
research: adjudication for claims/side-checks
```

Rules:

```text
DSH may create a build-time side-check
side-check is not claim_evidence
human or SciPal adjudication must promote it
```

## 13. Evidence and versions

```text
task -> run_id
run -> snapshot / model_version
result -> evidence_ids
```

Do not write authoritative claim state from the worker directly.

## 14. Observability

```text
task_id / run_id in every task lifecycle line
tool span: name, duration, status
JSONL task trace: logs/scheduler/tasks/<task_id>.jsonl
reconstruct: scripts/task_trace.py --task <id>
independent trace DB later (B7)
```

## 15. Failure boundaries

| Failure | Behavior |
|---|---|
| worker crash | lease expires; task reclaimable |
| repeated failure | failed after 3 attempts |
| sandbox timeout | failed with timeout code |
| human rejection | terminal/failed with reason |
| trace write failure | swallow; task unaffected |
| DB unavailable | API 503; no in-memory-only task |

## 16. Migration phases

### Phase 1 — task contract and table

```text
create task table
API create/read/cancel
no worker yet
```

### Phase 2 — single worker

```text
claim/heartbeat/complete/fail
one task type: paper_analysis
```

### Phase 3 — codeRAG sandbox

```text
code task
artifact capture
timeout/limits
```

### Phase 4 — HITL

```text
waiting_human
approval/adjudication
```

### Phase 5 — SciPal Orchestrator client

```text
SciPal Orchestrator submits/polls tasks
no scheduler clone
```

## 17. Acceptance

```text
task survives API restart
worker crash does not lose queued task
duplicate submission returns same task
cancel is idempotent
code task cannot read host secrets
research task cannot call shell
```

## 18. Resolved decisions

| ID | Decision |
|---|---|
| Q1 | new `agent_tasks` table |
| Q2 | worker concurrency = 1 |
| Q3 | lease = 60 seconds |
| Q4 | max attempts = 3 |
| Q5 | Docker sandbox first |
| Q6 | separate PostgreSQL instance for traces |
| Q7 | internal token first |

## 19. Phase 1 implementation gate

Phase 1 requires human approval because it adds:

```text
new table: agent_tasks
new routes:
  POST /api/agent-tasks
  GET /api/agent-tasks/<task_id>
  POST /api/agent-tasks/<task_id>/cancel
ARCHITECTURE.json updates
```

No worker, no sandbox, no HITL in Phase 1.

## 20. Phase 1 implementation status

```text
agent_tasks table applied
POST /api/agent-tasks
GET  /api/agent-tasks/<task_id>
POST /api/agent-tasks/<task_id>/cancel
auth: X-SCIPAL-Internal-Token (or legacy X-Scipal-Token)
```

Namespace changed from `/api/tasks` to `/api/agent-tasks` because the existing
`GET /api/tasks/<task_id>` route is owned by the legacy task manager.

## 21. Phase 2 implementation status

```text
single worker: services/scheduler/worker.py
claim: FOR UPDATE SKIP LOCKED
lease: 60s, heartbeat 20s
max attempts: 3
task type: paper_analysis (metadata_only)
```

## 22. Phase 3 implementation status

```text
code_rag worker path
reuses scripts/code_sandbox.py
network none, read-only workspace, cap-drop, non-root
image allowlist: scipal-app:latest / python:3.12-slim
timeout max 120s
result: stdout / stderr / exit_code / status
```

Artifacts are captured under `logs/agent_artifacts/<task_id>`; result JSON contains path/size/sha256 metadata (max 50 files / 5 MB).

## 23. Phase 4 implementation status

```text
waiting_human
agent_decision.py: approve / reject / rerun / dispute
worker honors requires_human
approve -> queued -> worker continues
reject -> failed
```

HTTP decision endpoint:

```text
POST /api/agent-tasks/<task_id>/decision
```

## 24. Phase 5 implementation status

```text
services/scheduler/client.py
scripts/dsh_task_client.py
```

SciPal Orchestrator can create/get/wait/cancel/decide through HTTP; it does not
clone the scheduler or write the task DB directly. DSH may reuse the same
client only as a build-time tool.

## 25. Review gate

Do not implement until:

```text
[ ] task contract approved
[ ] state machine approved
[ ] worker protocol approved
[ ] sandbox boundary approved
[ ] API route/architecture approval
```
