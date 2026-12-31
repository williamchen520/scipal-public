<div align="center">

# SciPal

**A local-first, human-in-the-loop research workbench for auditable evidence, execution and governance.**

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" />
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3-000000?style=flat-square&logo=flask&logoColor=white" />
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white" />
  <img alt="Vue" src="https://img.shields.io/badge/Vue-3-4FC08D?style=flat-square&logo=vuedotjs&logoColor=white" />
  <img alt="License" src="https://img.shields.io/badge/License-AGPL--3.0-blue?style=flat-square" />
  <a href="https://doi.org/10.5281/zenodo.24753778">
    <img alt="DOI" src="https://zenodo.org/badge/DOI/10.5281/zenodo.24753778.svg" />
  </a>
</p>

<p>
  <a href="#overview">Overview</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#capabilities">Capabilities</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#status">Status</a> ·
  <a href="#documentation">Documentation</a> ·
  <a href="#citation">Citation</a>
</p>

<p>
  <a href="README.zh-CN.md">简体中文</a> | <strong>English</strong>
</p>

</div>

<hr>

> **Status:** architecture stable; Personal Edition baseline tagged `personal-baseline-2026-12-18`; engineering governance plan E1–E16 complete.
> SciPal is a local-first research workbench: literature/code RAG, claims and evidence,
> review and artifacts, an independent arbitration loop, and a Harness test bench.
> It is **not** a clinical or regulated decision system.
>
> Positioning: [Scientific Evidence, Execution and Governance Substrate](docs/architecture/SciPal-Positioning.md) — SciPal is governance-first, not a model-first agent framework.

<a id="overview"></a>
## What SciPal is

SciPal is not a single chatbot and not a Harness-only framework. It is a **workbench plus independent control planes**:

```text
Human
  ├─ Browser / Web UI
  └─ optional external agent runtime (MCP/HTTP)
        │
        ▼
SciPal API / MCP gateway
  ├─ Literature RAG / Code RAG
  ├─ Bio Platform (ToolContract / validation / execution / incident)
  ├─ Claims / Evidence / Review / Artifacts
  ├─ Independent Arbitration
  ├─ Harness test bench
  └─ Agent plugins
```

The core rule is simple:

```text
Human owns goals and final decisions.
Agents own execution.
SciPal owns evidence, ledger, audit and state.
Arbitration owns conflict decisions — and does not depend on any agent.
```

DSH is an optional external agent runtime and maintenance tool. It reaches SciPal only through MCP/HTTP; SciPal's own orchestrator and workers do not depend on it. DSH never owns SciPal evidence, approval, audit or direct database writes.

## Who it is for

- **Researchers** who need evidence-backed literature, claims, code and review artifacts.
- **Research engineers** who need to author code, test it in a sandbox, and execute it on a registered device or execution backend.
- **Maintainers and auditors** who need explicit HITL gates, provenance, audit trails and rollback records.

It is **not** for autonomous approval, clinical/regulatory decisions, or claims that a model's output is automatically trustworthy.

## Hero case: a plausible proposal is not working code

An agent proposed a valid-looking change to add a docstring to `src/mathmod.py`, but it replaced the file and silently removed the existing `sub()` function. SciPal ran the real sandbox test and caught it:

```text
AttributeError: module 'mathmod' has no attribute 'sub'
```

After restoring `sub()`, the same test passed. SciPal's claim is not that the agent is smarter; it is that the agent's work can be checked, recorded and reviewed before it becomes scientific work.

- [Hero case report](docs/ops/Code-Workbench-Hero-Case-2026-12-23.md)
- [Demo script](docs/ops/Code-Workbench-Hero-Case-Demo-Script.md)
- [Real-data companion](docs/ops/Scanpy-PBMC3K-Case-2026-12-23.md)
- [Hidden parameter case](docs/ops/Code-Workbench-Parameter-Case-2026-12-23.md)
- Browser page: `/hero-case.html`
- One-command demo: `python scripts/run_hero_case_demo.py`

<a id="architecture"></a>
## Architecture in two views

### Functional map

![SciPal functional map](docs/architecture/assets/scipal-functional-map-en.png)

> For non-engineers: you set the goal and confirm key steps; SciPal gathers evidence, organizes work, records audit and helps produce traceable results. Tools and external agents assist but never approve.

### Runtime overview

![SciPal five-lane architecture](docs/architecture/assets/scipal-five-lane-architecture.png)

> Five lanes: **Human / Interaction and optional agent runtime / Domain / Data / Execution**. Human owns H1–H5; external agents never adjudicate; the SciPal runtime orchestrator and workers do not depend on DSH; scope gate and HITL state machine stay explicit.

More diagrams are indexed in [Architecture diagrams](docs/architecture/README.md): detailed human-in-the-loop architecture, Bio platform overview and detailed architecture, and the Personal baseline architecture. The [Functional Map](docs/architecture/Functional-Map.md) explains how to read them.

<a id="capabilities"></a>
## Core capabilities

- **Research and evidence** — literature/code RAG, claims, evidence refs, review surfaces, artifacts and publication renditions.
- **Independent arbitration** — conflict cases and decisions are separated from RAG agents; agents never write arbitration tables directly. See [Arbitration-Independence.md](docs/architecture/Arbitration-Independence.md).
- **Agent and plugin model** — AgentManifest / AgentResult / ArbitrationIntake contracts; plugin lifecycle, dependencies and permissions; Agent plugins add capabilities without changing the arbitration core. See [Agent-Contracts-Design.md](docs/architecture/Agent-Contracts-Design.md) and [Plugin-SDK.md](docs/architecture/Plugin-SDK.md).
- **Code and Bio execution** — code proposals, sandbox tests, CodeWorkspace derivations, ToolContract/ToolRelease gates, signed site execution, execution sites and peripheral-device contracts. See [Execution-Backend-Contract.md](docs/architecture/Execution-Backend-Contract.md) and [External-Execution-Contracts.md](docs/architecture/External-Execution-Contracts.md).
- **Harness** — controlled trials, snapshots, assertions, trace capture, replay and comparison. See [Harness-Boundary-and-MCP-Contract.md](docs/architecture/Harness-Boundary-and-MCP-Contract.md).
- **Governance** — HITL approval, actor/object authorization, permission dimensions, audit chain, prompt/secret boundaries and policy gates.
- **Observability and operations** — execution metrics/SLO, Decision Trace, DAG retry/idempotency, project quotas and offline release/rollback tooling.

Detailed architecture and Bio-specific views:

- [Detailed architecture](docs/architecture/assets/scipal-detailed-architecture.png)
- [Bio platform overview](docs/architecture/assets/bio-platform-overview.svg)
- [Bio platform detailed architecture](docs/architecture/assets/bio-platform-detailed.svg)
- [Bio-Platform-Architecture.md](docs/architecture/Bio-Platform-Architecture.md)

<a id="quick-start"></a>
## Quick start

```bash
# PostgreSQL 16 + pgvector is required.
# Create venv, install Python + web dependencies, create .env, run doctor/smoke.
python scripts/dev.py bootstrap

# Edit .env DSNs if needed, then start API + Vite workbench (Ctrl+C stops web).
python scripts/dev.py up

# Optional: inspect local prerequisites and service health.
python scripts/dev.py status
```

The API is served at `http://127.0.0.1:5000`; the Vue workbench is at
`http://127.0.0.1:5173`. For API-only development use
`python scripts/dev.py up --no-web`. Database DSNs and migrations still require
environment-specific configuration.

The API binds to `127.0.0.1` by default. For LAN or container access, set
`SCIPAL_HOST=0.0.0.0` explicitly (container compose files do this).

New to the workbench? Read the [Researcher User Guide](docs/guides/USER-GUIDE.md).

Personal operations: [Personal Runbook](docs/ops/Personal-Runbook.md).  
Deployment and recovery: [RUNBOOK.md](docs/RUNBOOK.md).

<a id="status"></a>
## Status and limits

- **Personal Edition baseline:** `personal-baseline-2026-12-18` (`7fcb834e`), with the [Personal baseline architecture](docs/architecture/assets/personal-baseline-architecture.svg), [release note](docs/releases/Personal-Baseline-2026-12-18.md) and [completion review](docs/audits/Personal-Baseline-Completion-Review.md). The baseline is a protocol/module baseline, not an end-to-end production wiring claim.
- **Engineering governance:** E1–E16 complete (PR #2151–#2166), with the [Engineering retrospective](docs/plans/2026-12-26-engineering-retrospective.xlsx).
- **Verification snapshot (2026-12-31):** 462 endpoint paths · 476 route+method · 43 blueprint groups · 156 locked migrations · 3790 unit/integration tests (77 skipped); default suite separated from environment suites. Environment-gated PostgreSQL/runtime tests are reported as skipped unless run with their explicit suite (`scripts/run_tests.py --require-test-db`); counts are generated in `reports/test-suite-map.json`.

The full delivery evidence, known limits and non-goals are in [Status, limits and verification](docs/status/README.md). Do not treat “module/protocol implemented and tested” as “every production path is fully wired”.

<a id="documentation"></a>
## Documentation

- [Documentation index](docs/README.md) and [Architecture diagrams](docs/architecture/README.md)
- [Developer guides](docs/guides/README.md) / [API reference](docs/api/README.md) / [Contract index](docs/contracts/README.md)
- [ARCHITECTURE.md](ARCHITECTURE.md) / [English Architecture](docs/en/Architecture.md)
- [Functional Map](docs/architecture/Functional-Map.md)
- [Bio Platform Architecture](docs/architecture/Bio-Platform-Architecture.md)
- [Personal Baseline Completion Review](docs/audits/Personal-Baseline-Completion-Review.md)
- [Engineering retrospective (E1–E16)](docs/plans/2026-12-26-engineering-retrospective.xlsx)
- [Plugin SDK](docs/architecture/Plugin-SDK.md) / [Decision Trace](docs/architecture/Decision-Trace.md)
- [STRIDE / OWASP LLM Threat Model](docs/security/STRIDE-OWASP-LLM-Threat-Model.md)
- [Offline release runbook](docs/ops/Offline-Release.md)
- [Development process](docs/en/Development-Process.md) / [Governance gates](docs/en/Engineering-Governance-Gates.md)
- [Full design-document index](docs/README.md)

License: see [docs/许可证说明.md](docs/许可证说明.md).

<a id="citation"></a>
## Citation

If you use SciPal in research, please cite the archived software release:

```text
Concept DOI: 10.5281/zenodo.24753778
Concept URL: https://doi.org/10.5281/zenodo.24753778
Current archived release DOI: 10.5281/zenodo.25833916
Current archived release URL: https://doi.org/10.5281/zenodo.25833916
```

Machine-readable citation metadata is available in
[CITATION.cff](CITATION.cff).
