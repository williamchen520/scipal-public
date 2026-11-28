# Module Handbook

> Date: 2026-11-28
> Baseline: `dev@1c18901`
> Purpose: locate modules and boundaries when adding features or Agents

## 1. Top-level map

```text
api_server_factory.py     Flask app factory
routes/                   HTTP API
services/                 domain services
mcp_server/               MCP servers
plugins/                  runtime plugins / adapters
frontend/                 web UI
deploy/sql/               migrations
tests/                    tests
scripts/                  guards / exports / runners
docs/                      architecture / governance / audits
```

## 2. services

### Retrieval

```text
services/search/          hybrid retrieval, RRF, rerank
services/evidence/        evidence ref / anchor / reanchor / aggregator
services/sentence/        sentence windows and context
services/retrieval/       channels and routing
```

### Claims / Review

```text
services/claims/          claim card / evidence / formal gate
services/proposals/       proposal / viewpoint
services/review/          review projects / outline / export
services/artifacts/       artifact manifest / rendition / publication
```

### Arbitration

```text
services/arbitration/
  contracts.py   ArbitrationCase / Decision / Feedback / Port
  service.py     evaluate / ensure / transition
  store.py       arbitration schema
  adapters/      claims / agent intake
```

Forbidden imports:

```text
services.claims
services.review
services.agents
```

### Harness

```text
services/harness/
  contracts.py   TrialSpec / Snapshot / TrialRun
  store.py       harness schema
  evaluator.py   exact / range / contains
  service.py     TrialService
  runner.py      TrialRunner
  adapters/      LocalAdapter / ExecutionAdapter
```

Forbidden:

```text
write claims/publication/arbitration tables
put a production Agent runtime into Harness
```

### Agents

```text
services/agents/
  contracts.py   AgentManifest / AgentResult / SubjectRef
  registry.py    AgentRegistry
  intake.py      ArbitrationIntake
  feedback.py    FeedbackRouter
  reference/     reference clustering vertical
```

New Agent adds only:

```text
manifest
adapter / handler
tests
```

No arbitration core changes.

### Platform

```text
services/db/             connection pool, tenant search_path
services/governance/     audit_events
services/security/       human_action
services/tasks/          tasks
services/watch/          literature watch
```

## 3. routes

```text
routes/claims.py          claim / evidence / formal gate
routes/arbitration.py     arbitration tickets
routes/artifacts.py       artifact manifest / export
routes/review*.py         review
routes/search*.py         retrieval
routes/runs.py            experiment_runs
routes/projects.py        projects
```

Rules:

```text
no complex SQL in routes
routes call services / projections
writes need auth + human action
```

## 4. mcp_server

```text
mcp_server/search_server.py    broad workbench tools
mcp_server/harness_server.py   Harness control plane (8 tools / 4 resources)
mcp_server/*_server.py         domain MCP servers
```

Harness tools:

```text
harness_list_trials
harness_get_trial
harness_submit_trial
harness_get_run
harness_cancel_run
harness_get_trace
harness_evaluate_run
harness_replay_run
```

## 5. plugins

```text
plugins/ports/*.json          port schemas
plugins/manifests/*.yaml      runtime manifests
plugins/adapters/*.py         implementations
plugins/*/plugin.toml         Flask plugin loader
```

Do not mix:

```text
services/plugins + plugins/manifests = Port/Adapter
plugins/sdk.py + plugin.toml          = Flask plugins
```

Agents use the former, not `plugin.toml`.

## 6. Data

```text
claims.claim_cards / evidence / events
publication.artifact_manifest / revisions / events / viewpoint_*
arbitration.cases / positions / events
harness.trials / snapshots / runs / assertions / trace_events
public.audit_events
public.evidence_rows
public.rag_evidence
```

Migrations:

```text
deploy/sql/NNN_*.sql
deploy/migrations.lock.json
```

## 7. Where to add features

| Need | Location |
|---|---|
| new HTTP API | `routes/` + `ARCHITECTURE.json` |
| new domain logic | `services/<domain>/` |
| new retriever | `services/plugins` port/adapter |
| new Agent | `services/agents/` + manifest |
| new Harness executor | `services/harness/adapters/` |
| new MCP tool | `mcp_server/`; check total tool count |
| new audit event | `services/governance/audit.py` |

## 8. New Agent checklist

```text
AgentManifest
AgentResult
execution adapter
arbitration policy
adjustable parameters
FeedbackHandler (optional)
tests: manifest / result / intake / feedback
```

Forbidden:

```text
direct arbitration writes
direct claim status changes
Agent private state in SciPal tables
```

## 9. Tests

```text
tests/test_agent_contracts.py
tests/test_agent_intake.py
tests/test_agent_registry.py
tests/test_agent_feedback.py
tests/test_agent_vertical.py
tests/test_arbitration_*.py
tests/test_harness_*.py
```

## 10. Commands

```bash
python scripts/validate_arch.py
python scripts/spec_compile.py --check
python scripts/migration_status.py --check
python scripts/schema_migration_guard.py
python scripts/contract_duplicate_guard.py
python scripts/capability_guard.py
python scripts/drift_guard.py --base origin/dev --strict
python scripts/reuse_gate.py --base origin/dev
python -m unittest discover -s tests -p "test_*.py"
```
