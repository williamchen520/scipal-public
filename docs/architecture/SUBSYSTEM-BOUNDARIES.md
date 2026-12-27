# Subsystem Boundaries

> Status: DECISIONS RECORDED (B1–B7); DSH is an optional external agent runtime, not a runtime dependency (clarified 2026-12-18); machine checks partial — P0 human gates + I9 scan + MCP surface policy landed 2026-12-16; credential isolation and remaining P1 checks pending.
> Date: 2026-11-22.
> Purpose: fix ownership, write authority, failure boundaries and forbidden
> dependencies before the DSH-SciPal scheduler work starts.
> This document does not claim that every boundary is machine-enforced yet.

## 1. Boundary principles

```text
1. One source of truth per data class.
2. A subsystem may read what it needs; write authority is explicit.
3. Orchestration is not evidence authority.
4. Tooling must not write the runtime database.
5. Fallback must be labeled; it must not masquerade as the primary path.
6. Async task state must survive a process restart.
7. Every boundary should have a test or a generated check, not only prose.
```

## 2. Subsystem inventory

| Subsystem | Primary responsibility | Writes | Reads | Must not do |
|---|---|---|---|---|
| DSH | optional external agent runtime and maintenance tool; orchestration, user interaction, tool selection, engineering review | session state, plans, side-check records via API; MCP/HTTP only | SciPal APIs | write SciPal DB directly; become a runtime dependency; make side-check the primary evidence chain |
| SciPal API | HTTP request lifecycle, auth, errors | session/audit metadata | services, PG | implement retrieval algorithms |
| Retrieval / RAG | query planning, recall, ranking, citations | run_id, retrieval traces | papers, sentences, embeddings | accept/reject claims |
| Ingestion | source -> ImportSession -> paper/sentence | imports, papers, sources, paragraphs, sentences | source files, configs | adjudicate claims |
| Evidence / claims | evidence binding, claim status, adjudication | claims, claim_evidence, adjudications | papers/sentences, retrieval runs | edit code or indexes |
| CodeRAG | code indexing and code search | code index, code snapshots | repositories | write research claims |
| MCP adapters | protocol forwarding | nothing durable | SciPal HTTP APIs | connect directly to PG |
| Frontend | display and user actions | localStorage UI state | SciPal APIs | hold authoritative data |
| SDD / codegraph | rules, static evidence, runtime trace maps | docs/architecture/generated, JSONL traces | source tree, configs | write runtime DB |
| Observability | alerts, traces, health | JSONL traces, alert state | request/tool events | change business data |
| PostgreSQL | authoritative persistence | transactional data | none | host tooling-only state |
| Data sandbox | local aggregation/classification | sandbox artifacts | local files | upload raw rows to cloud |

## 3. Data ownership

| Data | Source of truth | Writers | Readers |
|---|---|---|---|
| papers / metadata | PostgreSQL `papers` | ingestion + backend bulk import | retrieval, API, evidence |
| paragraphs / sentences | PostgreSQL | ingestion | retrieval, evidence |
| retrieval runs / evidence ids | PostgreSQL | retrieval | evidence, API |
| claims / adjudications | PostgreSQL | evidence/claim service | API, frontend |
| import sessions | PostgreSQL | ingestion | API, frontend, P7 bridge |
| code index | codeRAG store | codeRAG | code search API |
| codegraph static maps | `docs/architecture/generated/` | codegraph | SDD, reviewers |
| runtime traces | `logs/codegraph/runtime.jsonl` | observability | codegraph runtime map |
| UI history | browser localStorage | frontend | frontend only |
| architecture constitution | `ARCHITECTURE.json` | human-approved change | all |

Rule:

```text
If two subsystems need to write the same row, one of them is wrong.
```

## 4. Write-authority matrix

```text
DSH            -> no direct SciPal DB writes; side-check via API only
API            -> request/session/audit writes only
Worker         -> task execution transitions; not task ownership
Ingestion      -> imports, papers, sources, paragraphs, sentences
Backend bulk   -> papers via canonical validator + audit
Retrieval      -> run/evidence rows, never claim adjudication
Evidence       -> claims, claim_evidence, adjudications
CodeRAG        -> code index and sandbox artifacts only
Codegraph      -> generated docs + trace-store ingest only
Frontend       -> no server-side writes except through API
```

## 5. Interface boundaries

```text
DSH
  -> MCP tool / HTTP API
  -> SciPal API
  -> services
  -> PostgreSQL

codegraph
  -> source tree
  -> ARCHITECTURE.json / routes.json
  -> generated docs

tracing
  -> JSONL only
```

Forbidden:

```text
frontend -> PostgreSQL
MCP -> PostgreSQL direct
codegraph -> PostgreSQL
codegraph -> SQLite
DSH -> PostgreSQL direct
```

## 6. Sync vs async boundaries

| Operation | Owner | State |
|---|---|---|
| upload / create session | ingestion | PostgreSQL |
| process import | ingestion | PostgreSQL status |
| retrieval request | API/retrieval | request-scoped run |
| adjudication | evidence | PostgreSQL |
| runtime trace | observability | JSONL |
| codegraph generation | SDD tooling | generated files |

Rule:

```text
Long-running work must not depend on the HTTP request staying open.
```

## 7. Failure boundaries

| Failure | Behavior |
|---|---|
| RAG unavailable | report blocked; no silent direct-DB substitute |
| RAG returns nothing | return no-evidence, not fabricated evidence |
| import quality failure | `needs_review`, not silent build |
| codegraph stale | CI fails; no fake green |
| tracing write failure | swallow; never break the request |
| P7 tracking unavailable | import continues; tracking marked unavailable |
| code execution failure | sandbox error; no host fallback |

Rule:

```text
A fallback may exist, but it must be explicit and labeled.
```

## 8. Evidence boundary

```text
DSH may choose what to search.
SciPal decides what counts as evidence.
```

Allowed:

```text
rag_evidence          claim-eligible
direct_db_fallback    not claim-eligible without review
engineering_debug     never claim-eligible
```

Forbidden:

```text
DSH finds an answer by direct lookup, then reports "RAG retrieved it".
```

## 9. Tooling isolation

SDD and codegraph are development-time evidence tools:

```text
read: source tree, architecture, generated routes
write: docs/architecture/generated/, logs/codegraph/
never: PostgreSQL business tables, SQLite database, runtime state
```

`services/observability/tracing.py` writes JSONL only.
No SQLite is used by the current codegraph path.

## 10. Decisions (B1–B7)

| ID | Decision | Consequence |
|---|---|---|
| B1 | Retrieval owns `run_id` | evidence references the retrieval run; it does not mint a second id |
| B2 | API and worker are compatible | PostgreSQL task table is the single source of truth; API creates/reads, worker claims/transitions; neither keeps authoritative status in memory |
| B3 | Code execution sandbox belongs to CodeRAG | DSH may review code read-only; it has no write/execute authority over the sandbox |
| B4 | `papers` is not ingestion-exclusive | ingestion and backend bulk import may write, both through canonical validator + audit; retrieval is read-only |
| B5 | DSH may write side-checks, not the primary evidence chain | DSH writes `source=dsh_side_check` through API; cannot write `claim_evidence`/`adjudications`; human promotion required |
| B6 | YAML enters codegraph | add a YAML config extractor in the codegraph plan; JSON/TOML remain |
| B7 | Runtime traces use an independent trace database | not the main SciPal PostgreSQL database; JSONL remains an ingest buffer, not the long-term store |

### B2 compatibility contract

```text
API:
  create task
  read status
  request cancel

Worker:
  claim queued task
  transition running/completed/failed
  heartbeat

PostgreSQL task table:
  source of truth
  optimistic claim (status + version)
```

### B5 side-check contract

```text
DSH -> SciPal API -> side_check table
  source=dsh_side_check
  status=proposed
  never accepted directly

Promotion:
  human or SciPal adjudication reviews the side-check
  only then may it become claim evidence
```

## 11. Proposed machine checks

```text
check_import_boundaries.py      no forbidden module imports
boundary-map generation         subsystem -> allowed deps
route ownership check           route belongs to one blueprint
DB write ownership check        only named modules write named tables
codegraph isolation check       no psycopg/sqlite imports
trace store isolation check     trace DB is not the main PG database
side-check check                DSH cannot write claim_evidence/adjudications
```

Implemented:

```text
scripts/check_boundaries.py
docs/architecture/boundary-map.json
```

B1 boundary extension (2026-12-27):

```text
mcp-direct-db-readonly       warning -> error
site-runner-no-control-db    SiteRunner cannot import DB/routes/API modules
dsh-no-direct-db             DSH package cannot import DB or service modules
```

The SiteRunner rule covers `site_runner.py`, `site_runner_client.py` and
`site_bundle.py`; the central SiteJob registry remains a separate control-plane
owner. DSH package checks are future-facing because the package currently has
no Python implementation; their configuration boundary remains covered by
`check_dsh_secret_exposure.py`.

Current result:

```text
0 errors
0 warnings
```

`mcp_server/code_server.py` now forwards to the independent code-rag HTTP service;
it no longer carries a direct DB exception in `boundary-map.json`.
Each new check still needs a test and a CI step before becoming blocking.

## 12. Review checklist

```text
[ ] every subsystem has one owner
[ ] every data class has one writer
[ ] every long task has a durable state owner
[ ] every fallback is labeled
[ ] tooling cannot write runtime DB
[ ] evidence authority is SciPal, not DSH
[x] decisions B1-B7 recorded
[ ] B2 task-table state transitions tested
[ ] B5 side-check table and promotion path implemented
```

## 13. Non-goals

```text
do not build the scheduler before boundaries are agreed
do not use SQLite for runtime state
do not let codegraph become a runtime dependency
do not make DSH the evidence authority
```
