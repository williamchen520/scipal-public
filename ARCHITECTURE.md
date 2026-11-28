# SciPal — Architecture

> **Last updated:** 2026-11-28 · independent arbitration, Harness, Agent contracts, PG-only
> **Canonical machine-readable spec:** [ARCHITECTURE.json](ARCHITECTURE.json)
> **Overview:** [README.md](README.md) · [Architecture (中文)](docs/架构说明.md)

This is the short architecture entry point. Detailed decisions live in `docs/architecture/`.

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
  └─ DSH / Browser
       └─ MCP gateway
            └─ SciPal Workbench
                 ├─ Literature RAG
                 ├─ Code RAG
                 ├─ Claims / Evidence
                 ├─ Review / Artifacts
                 ├─ Independent Arbitration
                 ├─ Harness Test Bench
                 └─ Agent Plugins
```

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
367 route+method
31 blueprints
90 migrations
18 capability entries
112,115 production lines
```

## Non-goals

```text
no full rewrite into Harness
no second evidence ledger
no direct Agent writes to arbitration
no autonomous approval
no clinical / regulated decision use
```
