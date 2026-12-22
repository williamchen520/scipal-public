# SciPal — Architecture

> **Last updated:** 2026-12-19 · independent arbitration, Harness, Agent contracts, CodeAuthoring, optional external DSH runtime/provider, PG-only
> **Canonical machine-readable spec:** [ARCHITECTURE.json](ARCHITECTURE.json)
> **Overview:** [README.md](README.md) · [Architecture (中文)](docs/架构说明.md)

This is the short architecture entry point. Detailed decisions live in `docs/architecture/`.

## Functional view (for non-engineers)

![SciPal functional map](docs/architecture/assets/scipal-functional-map-en.png)

> Start with the user-facing flow: ask, gather evidence, confirm, execute and produce, review and conclude. Details of the system boundaries follow below.

## Design principle: human is a runtime node

```text
Human sets goals
  -> Agents execute
  -> Evidence enters the ledger
  -> Independent arbitration resolves conflicts
  -> Decisions feed back to Agents
```

Three guarantees:

```text
locatable evidence
repairable and verified changes
auditable decision chain
```

## Layers

![Detailed architecture](docs/architecture/assets/scipal-detailed-architecture.png)

![Five-lane architecture](docs/architecture/assets/scipal-five-lane-architecture.png)

```text
Human
  ├─ Browser / Web UI ──────────────┐
  └─ optional external DSH runtime ─┤
       (MCP/HTTP; optional ACP)     │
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

## DSH boundary

```text
DSH is an optional external agent runtime and maintenance tool.
It can run agent sessions, tools/skills, workflows, subagents and scheduled
maintenance tasks, and can be configured as an optional ACP v1 stdio
code-authoring provider.
When acting as a SciPal client it reaches SciPal only through MCP/HTTP.
SciPal's runtime orchestrator and workers do not depend on DSH.
DSH never owns SciPal evidence, approval, audit or direct database writes.
```

The runtime path is `Browser / Web UI -> SciPal API`; MCP is an optional
external boundary. DSH is replaceable and is not part of the evidence or
approval authority chain.

## Frontend surfaces

```text
web/                 primary Vue 3 + TypeScript + Vite SPA
frontend/            legacy HTML/JS; package-workbench is a governed exception
scripts/scipal_desktop.py   PyWebView desktop shell POC
```

The SPA calls `/api` only through `web/src/api/client.ts`. The desktop shell
starts a local Flask API on `127.0.0.1` with a per-run desktop token that
establishes a normal Flask session; it never connects to PostgreSQL or holds
model credentials. `ARCHITECTURE.json` and
`scripts/check_frontend_boundary.py` own this contract.

## Bounded contexts

| Context | Responsibility | Schema |
|---|---|---|
| Workbench | interactive research | `public`, `lib_ws_default` |
| Claims | claim cards, evidence | `claims` |
| Publication | artifacts, renditions | `publication` |
| Arbitration | cases, decisions, feedback | `arbitration` |
| Harness | trials, runs, assertions, trace | `harness` |
| Platform | audit, auth, outbox | `public`, `auth` |

Rules:

```text
do not write another context's physical tables
cross-context access uses ports, services or IDs
legacy tables stay read-only during soak
```

## Independent arbitration

```text
Agent / Claim
  -> EvidencePosition
  -> ArbitrationCase
  -> ArbitrationDecision
  -> optional ArbitrationFeedback
```

```text
arbitration does not import claims / review / agents
agents never write arbitration tables directly
legacy claim ticket writes are disabled in code and by DB trigger
```

See [Arbitration-Independence.md](docs/architecture/Arbitration-Independence.md).

## Agent plugins

```text
AgentManifest
  identity, schemas, engine, execution adapter,
  adjustable parameters, arbitration policy

AgentResult
  subject, actual, evidence refs, artifacts, metrics, trace

ArbitrationIntake
  validates and translates AgentResult into an ArbitrationCase
```

Adding a new Agent does not modify the arbitration core.
See [Agent-Contracts-Design.md](docs/architecture/Agent-Contracts-Design.md).

## Code capability

```text
CodeAuthoringProvider
  analyze / propose / propose_tests / repair

LocalCodeAuthoringProvider
  CodeRAG evidence + injected completion; proposal only

optional DshAcpCodeAuthoringProvider
  ACP v1 stdio; enabled only by explicit command

CodeProposal
  files / citations / effective parameters
  critical parameters / hidden critical flags

promotion
  CodeProposal -> CodeWorkspace candidate
  -> signed sandbox test attestation
  -> human-gated ToolRelease draft / derivation freeze
  -> separate ToolRelease approval
```

No provider can approve code, write production files, execute generated code
on the host, or bypass sandbox/review/promotion.
See [Bio-Agent-Code-Boundary-Table.md](docs/architecture/Bio-Agent-Code-Boundary-Table.md).

## Harness

```text
Harness
  ├─ TrialService
  ├─ SnapshotStore
  ├─ AssertionEvaluator
  ├─ TraceStore
  ├─ TrialRunner (local)
  └─ MCP gateway (8 tools / 4 resource templates)
```

Harness is a control plane, not the production Agent runtime.
See [Harness-Boundary-and-MCP-Contract.md](docs/architecture/Harness-Boundary-and-MCP-Contract.md).

## MCP boundary

```text
scipal-search       broad workbench tools
scipal-harness      Harness control plane
```

MCP is an external protocol, not an internal bus. Internal components use Port/Adapter.

## Current scale

```text
470 route+method
42 blueprint groups
147 locked migrations
18 capability entries
2901 unit/integration tests (70 skipped)
```

## Non-goals

```text
no full rewrite into Harness
no second evidence ledger
no direct Agent writes to arbitration
no autonomous approval
no clinical / regulated decision use
```
