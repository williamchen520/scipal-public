# ADR-B7: Trace Store

> Status: ACCEPTED
> Date: 2026-11-23
> Decision: design for a separate PostgreSQL instance; start with a separate logical database on the current instance (B-lite).
> Scope: runtime traces, not the main SciPal business database.

## 1. Context

Current runtime traces are JSONL. That is useful as an ingest buffer but not a
queryable long-term store.

Requirements:

```text
trace_id / span_id / parent_span_id
task_id / run_id
service / tool span name
started_at / duration_ms / status
attributes (allowlisted)
retention
failure does not affect task execution
```

Constraints:

```text
single user
low trace volume initially
main PostgreSQL already carries business data
B7 said: independent trace database, not the main SciPal PostgreSQL
```

## 2. Decision

```text
Target architecture: separate PostgreSQL instance
Initial implementation: B-lite
  same PostgreSQL server
  separate database: scipal_trace
  separate role: scipal_trace_writer
  separate backup/restore job
  separate retention policy
```

Why B-lite:

```text
logical isolation now
no second server to operate at low volume
migrate to a real instance by changing SCIPAL_TRACE_DSN only
```

This is a deliberate compromise, not a claim of physical isolation.

## 3. Data model

```sql
trace_events (
  event_id        text not null,
  -- primary key is (event_id, started_at) because the table is partitioned
  trace_id        text not null,
  span_id         text not null,
  parent_span_id  text,
  task_id         text,
  run_id          text,
  service         text not null,
  name            text not null,
  kind            text not null,        -- http | tool | service | task
  status          text not null,        -- ok | error | cancelled
  started_at      timestamptz not null,
  duration_ms     integer,
  attributes      jsonb not null default '{}'::jsonb,
  created_at      timestamptz not null default now()
)
```

Indexes:

```text
(trace_id, started_at)
(task_id, started_at)
(run_id, started_at)
(started_at)
```

Partitioning:

```text
monthly range partitions on started_at
drop partitions older than retention
```

Retention:

```text
default 90 days
configurable
```

## 4. Write path

```text
trace() -> JSONL buffer
        -> async batched writer
        -> scipal_trace.trace_events
```

Rules:

```text
1. trace failure never fails the task
2. at-least-once delivery
3. dedupe by event_id
4. flush on shutdown with timeout
5. JSONL remains for 7 days as replay buffer
```

No synchronous per-span DB transaction.

## 5. Read path

```text
trace_id -> full tree
task_id  -> task lifecycle
run_id   -> run-level timeline
```

Initial interface:

```text
CLI: scripts/trace_query.py --task <id> / --trace <id>
```

No HTTP route until a real UI/API need appears.

## 6. Security and privacy

```text
attributes allowlist
never write prompts, abstracts, full text, tokens, secrets
paper_id / sentence_id / counts / durations allowed
error strings truncated and scrubbed
```

Trace DB access:

```text
writer role: INSERT + SELECT (SELECT is required for ON CONFLICT dedupe)
reader role: SELECT only
no UPDATE/DELETE in application path
```

## 7. Failure boundaries

| Failure | Behavior |
|---|---|
| trace DB down | buffer JSONL; task continues |
| writer crash | replay from JSONL |
| duplicate event | ignored by event_id |
| partition full/disk | stop trace writes; alert; business unaffected |
| retention job fails | no data loss of business DB |

## 8. Migration phases

### Phase 0 — current

```text
JSONL only
task trace under logs/scheduler/tasks
```

### Phase 1 — B-lite schema

Status: APPLIED 2026-11-23.

```text
scipal_trace database created
trace_events partitioned table created
scipal_trace_writer / scipal_trace_reader created
writer INSERT / reader SELECT verified
```

### Phase 2 — async dual write

```text
JSONL + trace DB
verify counts and task reconstruction
```

### Phase 3 — query path

Status: APPLIED 2026-11-23.

```text
CLI query by task_id / trace_id
scripts/trace_query.py --task <id> / --trace <id>
verified against trace DB
```

### Phase 4 — retention

Status: script ready 2026-11-23 (dry-run verified).

```text
90-day trace delete
JSONL 7-day replay window
scripts/trace_retention.py --apply
```

### Phase 5 — optional physical split

Status: DEFERRED 2026-11-23. Current trace volume does not justify a second
instance; the DSN boundary already supports a later move.

```text
move scipal_trace to its own PostgreSQL instance
change SCIPAL_TRACE_DSN
no application rewrite
```

## 9. Acceptance

```text
task trace can be reconstructed from DB
trace DB down does not fail a task
duplicate events do not duplicate rows
retention removes old partitions
no prompt/full-text/secret in attributes
switching DSN to a new instance requires no code change
```

## 10. Non-goals

```text
not a metrics system
not a log aggregation platform
not an APM replacement
not a business ledger
not a multi-tenant trace service
```

## 11. Open decisions

| ID | Question | Proposed |
|---|---|---|
| T1 | retention | 90 days |
| T2 | batch size | 100 events / 2s |
| T3 | attributes limit | 4 KB per event |
| T4 | partition | monthly |
| T5 | reader API | CLI first |

## 12. Consequences

```text
business DB stays clean
trace volume can grow independently
single-user ops cost stays low at start
physical isolation is deferred, not forgotten
```
