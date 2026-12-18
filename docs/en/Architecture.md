# SciPal Architecture

> Date: 2026-12-18
> Baseline: `dev@37b22776`
> Position: human-in-the-loop research agent workbench
> Status: architecture stable; feature growth happens through Agent plugins

## 1. One sentence

```text
Humans set goals; Agents execute; SciPal keeps evidence and audit;
Arbitration decides conflicts; Harness runs regressions.
```

SciPal is not a single RAG app and not a Harness-only framework:

```text
Research Workbench
  + Independent Arbitration
  + Harness Test Bench
  + Agent Plugin System
  + Shared Audit and Data Boundaries
```

## 2. Principles

```text
1. Human in the loop: goals, approval and trade-offs belong to humans
2. Arbitration is independent of every Agent
3. Agents are plugins: adding one does not change arbitration
4. Agent results can enter arbitration through a normalized Intake
5. Harness is a control plane, not a second business ledger
6. Each bounded context owns its schema
7. Gates are deterministic; models do not self-certify
```

## 3. Layers

![Detailed architecture](../architecture/assets/scipal-detailed-architecture.png)

![Five-lane architecture](../architecture/assets/scipal-five-lane-architecture.png)

```text
Human
  ├─ Browser / Web UI ──────────────┐
  └─ optional external DSH runtime ─┤
       (MCP/HTTP only)              │
                                    ▼
                          SciPal API / MCP gateway
                                    └─ SciPal Workbench
                                         ├─ Literature RAG
                                         ├─ Code RAG
                                         ├─ Claims / Evidence
                                         ├─ Review / Artifacts
                                         ├─ Independent Arbitration
                                         ├─ Harness Test Bench
                                         └─ Agent Plugins
```

### DSH boundary

```text
DSH is an optional external agent runtime and maintenance tool.
It can run agent sessions, tools/skills, workflows, subagents and scheduled
maintenance tasks, and reaches SciPal only through MCP/HTTP.
SciPal's runtime orchestrator and workers do not depend on DSH.
DSH never owns SciPal evidence, approval, audit or direct database writes.
```

The runtime path is `Browser / Web UI -> SciPal API`; MCP is an optional
external boundary. DSH is replaceable and is not part of the evidence or
approval authority chain.

### Interaction

```text
frontend/        web workbench
routes/          HTTP API
mcp_server/      MCP stdio servers
```

### Research workbench

```text
services/search/       literature / code retrieval
services/review/       review, outline, export
services/claims/       claims, evidence, formal gate
services/artifacts/    artifact manifest, rendition, publication
```

### Arbitration

```text
services/arbitration/
  contracts.py   ArbitrationCase / Decision / Feedback / Port
  service.py     evaluate / ensure / transition
  store.py       PostgreSQL persistence
  adapters/      claims / agent intake
```

Guarantees:

```text
arbitration does not import claims / review / agents
agents never write arbitration tables directly
legacy claim ticket writes are disabled in code and by DB trigger
formal decisions still require human approval
```

### Harness

```text
services/harness/
  contracts.py   TrialSpec / Snapshot / TrialRun
  store.py       harness schema
  evaluator.py   deterministic assertions
  service.py     TrialService
  runner.py      TrialRunner
  adapters/      local execution
```

State is isolated:

```text
harness.trials / snapshots / runs / assertions / trace_events
```

### Agent plugins

```text
services/agents/
  contracts.py   AgentManifest / AgentResult
  registry.py    AgentRegistry
  intake.py      ArbitrationIntake
  feedback.py    FeedbackRouter
  reference/     reference clustering vertical
```

Agents own:

```text
data
engine
AI execution
internal state
adjustable parameters
```

SciPal stores contracts, results, evidence references and audit.

## 4. Data boundaries

| Schema | Owner | Key tables |
|---|---|---|
| `claims` | Claims | claim_cards / evidence / events |
| `publication` | Publication | artifact_manifest / revisions / events / viewpoint_* |
| `arbitration` | Arbitration | cases / positions / events |
| `harness` | Harness | trials / snapshots / runs / assertions / trace_events |
| `public` | Platform | audit_events / evidence_rows / rag_evidence |
| `auth` | Identity | users / sessions |
| `lib_ws_default` | Legacy tenant | frozen |

Rules:

```text
do not write another context's physical tables
cross-context access uses ports, services or IDs
legacy tables stay read-only during soak
```

## 5. Four main flows

### Interactive research

```text
User -> Web (or DSH via MCP/HTTP) -> Flask/MCP -> retrieval/evidence/review -> artifact
```

### Agent execution

```text
AgentManifest -> Agent.execute -> AgentResult
  -> EvidenceRef / ArtifactRef
  -> Claim / Run / Artifact
```

### Arbitration

```text
AgentResult / Claim Evidence
  -> ArbitrationIntake
  -> ArbitrationCase
  -> ArbitrationDecision
  -> optional Feedback
```

### Harness regression

```text
Trial -> Snapshot -> TrialRunner -> Assertions
  -> Trace
  -> Replay / Compare
```

## 6. MCP boundary

```text
scipal-search       broad workbench retrieval/download/QA
scipal-harness      Harness control plane
  8 tools
  4 resource templates
```

Rules:

```text
MCP is an external protocol, not an internal bus
internal components use Port/Adapter
Harness MCP does not expose all 35+ workbench tools
```

## 7. Current scale

```text
467 route+method
42 blueprint groups
136 locked migrations
18 capability entries
2693 unit/integration tests (68 skipped)
```

## 8. Non-goals

```text
no full rewrite into Harness
no second evidence ledger
no direct Agent writes to arbitration
no autonomous approval
Harness is not the production Agent runtime
```

## Bio platform extension

![Bio platform architecture overview](../architecture/assets/bio-platform-overview.svg)

![Bio platform detailed architecture](../architecture/assets/bio-platform-detailed.svg)

See [Bio-Platform-Architecture.md](../architecture/Bio-Platform-Architecture.md) for the ToolContract, separate RAG instances, validation/promotion, signed site execution and incident/repair architecture.
