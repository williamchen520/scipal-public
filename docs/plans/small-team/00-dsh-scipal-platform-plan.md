# Small-Team DSH × SciPal Platform Plan

> Status: implemented; status reconciled with code evidence 2026-12-21.
> Audience: independent developer / small team.
> Scope: single-user, public-network, code-heavy phase.
> Companion: `docs/research/DSH-SciPal-boundary-pre-study.md`.

## 1. Decision

```text
Do not build a full scheduler or platform control plane now.
Use DSH as the agent platform.
Use SciPal as the domain execution and evidence backend.
Add only the smallest durable pieces that remove real pain.
```

This is not a compromise. It is the correct cost/benefit point for one user.

## 2. Work plan

Status values:

```text
TODO       not started
DOING      in progress
BLOCKED    waiting on a human or external dependency
DONE       accepted with evidence
DEFERRED   intentionally postponed
```

| ID | Work item | Output | Acceptance | Priority | Status |
|---|---|---|---|---|---|
| S0 | Boundary and decision record | This document + pre-study | decisions and non-goals are explicit | P0 | DONE |
| S1 | Task envelope | `task_id/run_id/evidence_id/snapshot_id` | one task can be traced end-to-end | P0 | DONE |
| S2 | DSH plugin for SciPal tools | plugin calls SciPal APIs | task can be submitted and polled from DSH | P0 | DONE |
| S3 | Durable task table | `tasks` row per run | `queued/running/waiting_human/completed/failed` visible | P0 | DONE |
| S4 | Single worker | one background worker | tasks >30s do not block HTTP; restart does not lose queued work | P0 | DONE |
| S5 | Code execution sandbox | isolated runner | timeout, memory cap, no secrets, artifacts saved | P0 | DONE |
| S6 | One HITL checkpoint | approval/adjudication record | decision has actor, timestamp, target, reason | P1 | DONE |
| S7 | Structured logs | task/tool/model/duration/error | one run can be reconstructed from logs | P1 | DONE |
| S8 | Fallback-lite review | decision memo | revisit only when triggers fire | P2 | DEFERRED |
| S9 | Multi-user control plane | auth/tenant/quota | only after multi-user trigger | P2 | DEFERRED |

## 4. Reconciliation evidence (2026-12-21)

```text
S1  routes/agent_tasks.py, services/scheduler/task_trace.py,
    tests/test_agent_tasks.py, tests/test_runtime_correlation.py
S2  packages/dsh-scipal/bridge-contract.json,
    tests/test_dsh_boundary_governance.py
S3  deploy/sql/058_agent_tasks.sql, deploy/sql/135_agent_async_jobs.sql
S4  services/scheduler/worker.py, tests/test_scheduler_worker.py
S5  services/runtime/sandbox_client.py, tests/test_code_sandbox.py
S6  services/scheduler/hitl.py, tests/test_scheduler_hitl.py
S7  services/scheduler/task_trace.py, task detail ?trace=1
```

## 3. Execution order

### Phase A — contract and plugin

```text
S1 task envelope
S2 DSH plugin
S3 task table
```

Acceptance:

```text
DSH submits a SciPal task
-> task_id returned
-> status can be polled
-> run_id and evidence_id persisted
```

### Phase B — execution

```text
S4 single worker
S5 sandbox
```

Acceptance:

```text
a 10-minute code task survives HTTP timeout
a failed task can be retried
generated code cannot read host secrets
```

### Phase C — human and observability

```text
S6 HITL checkpoint
S7 structured logs
```

Acceptance:

```text
one approval is auditable
one failed run can be diagnosed without guessing
```

### Phase D — review gates

```text
S8 fallback-lite review
S9 multi-user review
```

Do not start these without a trigger.

## 4. Trade-off decision table

| Decision | Options considered | Chosen | Why | Revisit when |
|---|---|---|---|---|
| Orchestrator | DSH / build own / LangGraph / Temporal | DSH now | already has planning, tools, interaction, HITL | DSH blocks work or multi-user |
| DSH extension | plugin / fork / sidecar | plugin | lowest maintenance; keeps DSH upgrade path | plugin API cannot support a required task |
| Durable execution | none / task table + worker / Temporal | task table + worker | enough for one user; cheap | tasks exceed hours or need strict recovery |
| Agent graph | fixed DAG / LangGraph | fixed DAG first | reproducible, easier to debug | task needs dynamic branching |
| RAG platform | SciPal / LlamaIndex / Haystack / cloud RAG | SciPal | evidence/adjudication already there | retrieval quality or ingestion blocks |
| Evidence authority | DSH / SciPal | SciPal | corpus, run_id, claim, adjudication live there | never: this is a boundary |
| Human review UI | DSH / SciPal / Argilla | SciPal | existing claims/adjudication schema | annotation volume needs a dedicated tool |
| Code execution | DSH shell / SciPal sandbox / cloud runner | SciPal sandbox | reproducibility and isolation | sandbox cannot meet resource needs |
| Observability | logs / Langfuse / Phoenix | structured logs first | low cost; enough for one user | need cross-run analytics or cost attribution |
| Multi-tenant | now / later | later | no current users; large surface | external users or data isolation requirement |
| Research mode | now / later | later | public data, code-heavy phase | private/clinical data or publication claims |

## 5. What to borrow from big tech

```text
LangGraph   state graph + checkpoint + interrupt
Temporal    retry, timeout, human wait, recovery
OpenAI      tracing + guardrails
Microsoft   workflow + HITL
AWS/Azure   citation/grounding patterns
LlamaIndex  citation binding
Haystack    pipeline components
```

Borrow the pattern, not the platform.

## 6. What not to build

```text
full scheduler
multi-tenant control plane
agent registry
plugin marketplace
custom evaluation platform
full observability stack
research arbitration UI before research mode
```

## 7. Minimal technical contract

```json
{
  "task_id": "task_...",
  "run_id": "run_...",
  "mode": "engineering",
  "type": "code_rag",
  "input": {},
  "evidence_ids": [],
  "snapshot_id": "",
  "status": "queued"
}
```

Rules:

```text
task_id is stable
run_id is per execution attempt
evidence_ids only from SciPal RAG
snapshot_id pins corpus/index/model
status is durable, not in-memory
```

## 8. Risks and controls

| Risk | Control |
|---|---|
| DSH session state is mistaken for durable state | tasks table is source of truth |
| generated code runs in web process | sandbox worker |
| engineering debug becomes research evidence | evidence labels and mode boundary |
| plugin couples to DSH internals | call SciPal HTTP/MCP APIs only |
| over-building platform | each item needs a trigger and acceptance |
| two systems drift | one primary orchestrator, one narrow fallback |

## 9. Revisit triggers

| Trigger | Action |
|---|---|
| DSH unavailable blocks work | start S8 fallback-lite review |
| task exceeds HTTP timeout | implement S3/S4 immediately |
| code execution incident | harden S5 before further work |
| second user appears | start S9 review |
| private/clinical data arrives | activate research mode and arbitration |
| publication claim required | activate evidence/adjudication |
| task volume makes manual dispatch painful | consider queue/priority |

## 10. Definition of done for this plan

```text
[ ] S1 accepted
[ ] S2 accepted
[ ] S3 accepted
[ ] S4 accepted
[ ] S5 accepted
[ ] S6 accepted
[ ] S7 accepted
[ ] S8/S9 explicitly deferred or triggered
```

Until then:

```text
DSH is the orchestrator.
SciPal is the domain and evidence backend.
No independent scheduler.
No research mode.
```
