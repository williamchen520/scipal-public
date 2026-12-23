# SciPal — Human-in-the-Loop Research Agent Workbench

> **Status: architecture stable; Personal Edition baseline tagged 2026-12-18; DSH is an optional external agent runtime, mainly for SciPal maintenance/development; BioAgent code capability defaults to the local provider; features are added through Agent plugins.**
> SciPal is a local-first research workbench: literature/code RAG, claims and evidence,
> review and artifacts, an independent arbitration loop, and a Harness test bench.
> Not a clinical or regulated decision system.
>
> Positioning: [Scientific Evidence, Execution and Governance Substrate](docs/architecture/SciPal-Positioning.md) — SciPal is governance-first, not a model-first agent framework.

[简体中文](README.zh-CN.md) | **English**

## Hero case: a plausible proposal is not working code

An agent proposed a valid-looking change to add a docstring to `src/mathmod.py`,
but it replaced the file and silently removed the existing `sub()` function.
SciPal ran the real sandbox test and caught it:

```text
AttributeError: module 'mathmod' has no attribute 'sub'
```

After restoring `sub()`, the same test passed. SciPal's claim is not that the
agent is smarter; it is that the agent's work can be checked, recorded and
reviewed before it becomes scientific work.

- [Hero case report](docs/ops/Code-Workbench-Hero-Case-2026-12-23.md)
- [Demo script](docs/ops/Code-Workbench-Hero-Case-Demo-Script.md)
- [Real-data companion](docs/ops/Scanpy-PBMC3K-Case-2026-12-23.md)
- [Hidden parameter case](docs/ops/Code-Workbench-Parameter-Case-2026-12-23.md)
- Browser page: `/hero-case.html`
- Reproduce: `python scripts/run_code_workbench_hero_case.py`
- One-command demo: `python scripts/run_hero_case_demo.py`
- Literature flow: `python scripts/run_literature_end_to_end.py`

## Functional map (for non-engineers)

![SciPal functional map](docs/architecture/assets/scipal-functional-map-en.png)

> Start here if you are not a software engineer. You set the goal and confirm key steps; SciPal gathers evidence, organizes the work, records audit, and helps produce traceable results. Tools and external agents assist but never approve.

### Detailed functional workflow

![SciPal functional modules and workflow](docs/architecture/assets/scipal-functional-detailed-en.png)

> Module-by-module handoffs: research intake, knowledge retrieval, evidence organization, human confirmation, code capability, bio experiment execution, results and artifacts, and review. Regression test bench, audit/governance and optional Agents/DSH are supporting capabilities that do not change approval authority. See [Functional Map](docs/architecture/Functional-Map.md) for the reading guide.

## Architecture at a glance

![SciPal detailed human-in-the-loop architecture](docs/architecture/assets/scipal-detailed-architecture.png)

> Detailed view: human decisions, browser/Web UI, optional external DSH agent runtime over MCP/HTTP, optional DSH ACP code-authoring provider, SciPal domain services and control planes, independent arbitration, code capability, Harness, data boundaries and execution loop.

![SciPal five-lane architecture](docs/architecture/assets/scipal-five-lane-architecture.png)

> Five lanes: **Human / Interaction and optional agent runtime / Domain / Data / Execution**. Human owns H1–H5; DSH is an optional external agent runtime and never adjudicates; SciPal's runtime orchestrator and workers do not depend on DSH; scope gate and HITL state machine stay explicit.


## Bio platform architecture

![Bio platform architecture overview](docs/architecture/assets/bio-platform-overview.svg)

> Overview: tool knowledge, separate RAG instances, execution, validation and audit planes. Optional external agent runtimes inspect, submit and propose over MCP/HTTP; they do not approve.

![Bio platform detailed architecture](docs/architecture/assets/bio-platform-detailed.svg)

> Detailed view: ToolContract lifecycle, domain-separated RAG, signed site execution, L3 promotion, incident/repair and audit provenance; external agent runtimes are not part of the approval authority.

The Bio platform shares the existing SciPal control planes, evidence protocol and audit boundaries. It does not merge tool documentation with papers, and does not claim external CADD/WES/GWAS or real HPC validation. DSH is an optional external agent runtime, not a runtime dependency of the Bio platform. See [Bio-Platform-Architecture.md](docs/architecture/Bio-Platform-Architecture.md).

## Personal Edition baseline

![SciPal Personal baseline architecture](docs/architecture/assets/personal-baseline-architecture.svg)

> Personal Owner / Maintainer workbench: PostgreSQL-only runtime, ModelGateway, plugin manifest/model bindings, HITL self-approval, audit, backup/restore, code index freshness, and Personal runbook. DSH is an optional external agent runtime, not a runtime dependency.

```text
baseline tag: personal-baseline-2026-12-18
target: 7fcb834e
release note: docs/releases/Personal-Baseline-2026-12-18.md
```

**Actual delivery status** (see [completion review](docs/audits/Personal-Baseline-Completion-Review.md)):

```text
Wired and verified in the baseline:
  config/bootstrap/doctor, plugin manifest registry, ModelGateway call sites,
  plugin model_binding -> actual claim-verifier-nli adapter,
  ModelGateway raw identifier-field guard + chat_record deidentified path,
  ModelGateway automatic text pseudonymization when pseudonym key is configured,
  ModelGateway known-ID exact pseudonymization (JSON list),
  code_health consuming code_revalidations freshness,
  PluginRunner audit_sink in the plugin_run worker path,
  Orchestrator in the plugin_dag worker path,
  BoundedAgentLoop in the agent_loop worker path,
  DurableAsyncResultInbox + agent_async/agent_async_result paths,
  reference_clustering async producer bridge,
  generic agent producer registry,
  bio_fixture non-reference Agent adapter (synthetic FixtureBioRunner),
  scanpy_step non-reference Agent adapter (fixed step; requires SCIPAL_SCANPY_PYTHON),
  scanpy_workflow non-reference Agent adapter (PBMC3K contract; explicit approved_nodes),
  sequence_qc non-reference Agent adapter (FASTA/FASTQ QC, root-scoped),
  bed_stats non-reference Agent adapter (BED interval QC, root-scoped),
  real Scanpy workflow smoke on synthetic h5ad (scanpy 1.12.6),
  real PBMC3K dataset workflow smoke (2700 × 32738),
  persistent BioRun/BioStep registry smoke (9 steps/9 checkpoints/1 event),
  real Scanpy PBMC3K through persistent registry (9 steps/9 checkpoints/1 event),
  real Scanpy PBMC3K + persisted review_after gate approvals (3 reviews),
  persisted approve_before gate smoke,
  durable Scanpy worker end-to-end (queue + 3 gates + completed),
  Scanpy worker daemon start/install scripts,
  BioCode capability contract + local CodeRAG code-authoring provider (proposal only),
  code-implementation execution requires explicit human action token + approve=true,
  CodeProposal -> CodeWorkspace untested candidate derivation,
  signed sandbox result attestation updates candidate derivation test status,
  direct derivation creation only accepts test_status=not_run,
  ToolRelease creation requires human action + derivation test evidence,
  ToolRelease draft creation freezes the reviewed derivation,
  effective parameter extraction from Python/Nextflow proposals; hidden critical constants flagged,
  R/shell/YAML/Snakemake effective parameter extraction,
  optional DSH ACP v1 stdio code-authoring provider (opt-in, not runtime dependency),
  BioAgent code authoring defaults to SciPal local provider; DSH is optional and mainly serves SciPal maintenance/development,
  code implement route uses the local provider by default and needs no DSH,
  bio_code_author worker task runs the local provider inside the scheduler worker,
  bio_code_author can optionally create a CodeWorkspace candidate derivation,
  CodeProposal carries effective parameters, critical parameters and hidden critical flags,
  code capability golden tasks for parameter/proposal contracts,
  CodeAuthor propose_tests surface with test-file validation,
  audit event v2 schema/versioning and code capability event coverage,
  object-bound human approval records, five-state gate results, derivation freeze approval,
  release approval/gate enforcement, approval HTTP issuance route, audit report/UI visibility,
  parameter digests, stale checks, run-entry stale blocking, and run override stale rules,
  code proposal and bio_code_author worker audit events,
  stale_warning audit events,
  code capability audit coverage gate profile,
  runtime governance audit coverage gate profile,
  runtime coverage includes approval revocation and memory expiry,
  runtime coverage includes full approval lifecycle events,
  code / environment / evidence digest stale chain,
  parameter fact origin / confidence / evidence / unresolved provenance,
  parameter fact nullable / return_type / unresolved_reason,
  inferred docs / PDF / LLM parameter facts,
  real PDF file reader for inferred parameter facts,
  parameter-level memory PostgreSQL E2E audit sequence,
  parameter-level memory explicit expiry audit event,
  approval revocation audit event,
  approval revocation covered in PostgreSQL E2E,
  LLM parameter facts enter code proposals as inferred,
  optional external approval trust-root signature,
  approval trust-root key rotation,
  approval trust-root key file support,
  approval trust-root covered in code capability E2E,
  audit report UI approval scope and run/checkpoint correlation,
  audit report UI shows approval signature state,
  audit report UI verifies approval signature status,
  audit report UI shows effective approval expiry state,
  audit report UI shows BioRun stale status and memory hint counts,
  audit report UI expands BioRun memory hint details,
  audit report UI shows parameter memory reason and expiry,
  Audit Chain v2 implementation status in design doc,
  approval revocation HTTP route and audit UI action,
  audit UI revoke action prompts for a reason,
  approval revocation reason in audit report,
  human.approval.expired event on expired use,
  approval expiry sweeper and CLI,
  parameter memory hint filtering/sorting and expiry sweeper,
  human.approval.denied event on failed use validation,
  Code Workbench proposal UI with parameter provenance,
  Code Workbench parameter details: nullable / return_type / unresolved_reason,
  unresolved critical parameter freeze gate,
  persisted five-state gate results and gate_evaluated audit events,
  Personal self-approval allowlist for code freeze and tool release gates,
  PostgreSQL code capability E2E audit sequence test,
  approval scope enforcement,
  parameter-level memory for tool outcomes,
  parameter memory report/UI visibility,
  BioRun completion writes parameter-level memory,
  BioRun planning carries parameter memory hints,
  BioStep checkpoint and human approval audit events,
  ActionUnit adapter over workflow contracts with contract-hash version,
  ActionUnit remains a workflow contract projection (decision record),
  audit report filters/pagination and CSV/JSON export,
  audit report recent query uses materialized CTE and indexes,
  README and architecture scale counters checked against generated sources,
  governance exception structure and PR ordering checked,
  code budget baseline documented and strict gate enforced,
  PackageProfile v0 extracts Python/R/Nextflow package facts without LLM,
  PackageGraph v0 resolves callers/callees/tests/public API with snapshot evidence,
  Code Intelligence tool gateway and bounded context composer,
  RefactorPlan v0 for split/move/rename/delete with shims and test impact,
  Compatibility Gate v0 for API diff, tests, golden output and promotion verdict,
  multi-language sandbox runners for Python, R and Nextflow,
  BioCodeRules v0 rules with PASS/FAIL/NA evidence and RefactorPlan gate,
  Package Workbench UI for graph, plan, compatibility and decision preview,
  model-agnostic CodeAuthoringProvider adapter over Code Intelligence tools,
  Code Intelligence audit events for analysis, graph queries, plans, gates and decisions,
  Code Intelligence benchmark with package understanding/split/API-upgrade golden tasks,
  content-addressed parse/graph/context caches with snapshot invalidation,
  Archify Code Analysis pilot: boundary config, baseline and parity adapter,
  optional Archify local CI and audit event integration,
  read-only architecture_diagnostics tool with snapshot artifacts and bounded findings,
  BioCode architecture capability flags and provider evidence propagation,
  bio_code_author worker explicit snapshot diagnostics artifact wiring,
  optional live Archify diagnostics provider behind SCIPAL_ARCHIFY_LIVE,
  mandatory CodeProposalGate before bio_code_author candidate creation,
  worker gate inputs for package profile, C4 compatibility and test results,
  audited code.proposal_gate.evaluated events before candidate creation,
  signed sandbox test attestation and proposal digest verification in the gate,
  verified test attestation applied to created candidate derivations,
  human-approved sandbox execution feeding signed tests into the proposal gate,
  canonical JSON payload digests for attestations and policy snapshots,
  Package Workbench renders CodeProposalGate evidence and Archify diagnostics,
  CLI bundle builder for real package roots feeding Package Workbench,
  CLI bridge from Package Workbench decision JSON to code.review.decided,
  Package Workbench loads same-origin bundle URLs,
  bundle_digest binding between workbench decisions and bundle content,
  PyWebView desktop-shell POC with per-run local desktop token,
  desktop shell can serve the built Vue SPA from web/dist with SPA fallback,
  desktop shell remote-backend mode and headless --serve sidecar mode,
  production code budget excludes frontend/ and web/,
  Package Workbench panel available in the Vue /bio/code page,
  desktop shell resolves the local tenancy owner for the desktop session,
  PyInstaller desktop packaging POC command (dry-run plus bundle inputs),
  PyInstaller desktop POC build validated; output heavy because ML stack is bundled,
  thin remote PyInstaller client validated at about 35 MB,
  remote client first-run URL config, version, and 17 MB release zip,
  remote desktop checksum and PowerShell portable installer, validated,
  POST /api/code/review-decisions records human workbench decisions in audit,
  Vue Package Workbench submits decisions through the review-decisions API,
  review decision service requires approved/rejected and a human actor,
  backend health/startup version comes from config.settings.APP_VERSION,
  pooled PostgreSQL execute/executemany emit db.sql runtime spans,
  runtime map joins route events to service/db spans as observed runtime_call edges,
  route/service/db spans carry parent_span_id chains for trace trees,
  task detail supports ?trace=1 for reconstructed task trace,
  review-decision API verifies bundle_digest when a bundle is supplied,
  review-decision API derives plan_digest from the supplied bundle,
  audit query supports aggregate_type=code_review for review decisions,
  DSH deployment isolation doctor checks inherited DB DSNs and token exposure,
  BioContextPack contract with bounded tokens, layers, edges and canonical digest,
  BioContextAssembler reads case/tool/evidence/run/audit records without raw payloads,
  BioContextPolicies apply stage budgets, deterministic priority and redaction,
  bio.context.used audit events bind context_digest, evidence refs and trace keys,
  provider handoff injects the same bounded BioContextPack for local/DSH/tool providers,
  Stage II feedback adds bounded feedback links and refines candidate skills only,
  offline evolution clusters episodes and reports replay metrics as human-gated candidates,
  TS Agent provider boundary accepts BioContextPack and strips DB/human-action env,
  TS Agent Context Anchor and stage capability policy are defined,
  TS Agent gateway grants are short-lived scoped HMAC grants with tool audit,
  TS Agent context snapshots are TTL/data_class-bound and re-handoff ready,
  provider.context.compacted audit records anchor and summary digest metadata,
  failed compaction can re-handoff the exact snapshot and anchor,
  TS Agent L3/L4 gateway actions require server-side human approval,
  TS Agent session policy enforces TTL, recursive redaction and first-party extension allowlist,
  TS Agent sandbox spec enforces network none, read-only, cap-drop and resource limits,
  TS Agent threat-model tests cover grants, human gate, sandbox, session and anchor abuse,
  Pi context-anchor extension re-injects the anchor before every model request,
  ts_agent.session.bound links provider session to agent version and context digest,
  TS Agent provider benchmark harness reports quality, latency, safety and cost fields,
  TS Agent evaluation can execute proposals in the Docker sandbox and report test pass rate,
  Desktop release check verifies checksum and Authenticode status for SciPalRemote,
  desktop shell defaults to built Vue SPA and supports --legacy fallback,
  frontend Playwright audit and workbench regression,
  DSH ACP transport smoke (initialize/session/prompt reached; model auth missing),
  worker install HKCU Run fallback smoke,
  worker install schtasks.exe fallback attempt,
  PostgreSQL 16 restore drill (Docker, digest verified),
  100k rows/table PostgreSQL restore scale drill,
  concurrent two-target PostgreSQL restore drill (50k rows/table),
  1M rows/table PostgreSQL restore drill,
  scheduled code revalidation bridge,
  task/correlation/effect/operation/retry controls, HITL marker + decision audit,
  Personal UI copy, runbook, reproducible tag.

Implemented as module/protocol + offline tests, but not fully wired into
every production path:
  DSH ACP model execution (DEEPSEEK_API_KEY) / actual Task Scheduler validation / broader bioinformatics agents,
  regex-based/known-ID free-text identifier detection (configurable), full
  production dataset restore timing, and production worker wiring.
```

The tag is a reproducible **protocol/module baseline**, not a claim that every
runtime path has end-to-end production wiring. Do not start `scipal-enterprise`
from it until the wiring gaps above are accepted or closed.

---

## 1. What SciPal is

SciPal is not a single chatbot and not a Harness-only framework. It is a **workbench plus independent control planes**:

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
                                         ├─ Bio Platform
                                         │    ├─ ToolContract / ToolRelease
                                         │    ├─ tool_docs / literature RAG instances
                                         │    ├─ validation / promotion
                                         │    └─ execution / incident audit
                                         ├─ Claims / Evidence
                                         ├─ Review / Artifacts
                                         ├─ Independent Arbitration
                                         ├─ Harness Test Bench
                                         └─ Agent Plugins
```

DSH boundary update (2026-12-18):

```text
DSH is an optional external agent runtime and maintenance tool.
It can run agent sessions, tools/skills, workflows, subagents and scheduled
maintenance tasks, and reaches SciPal only through MCP/HTTP.
SciPal's own runtime orchestrator and workers do not depend on DSH.
DSH never owns SciPal evidence, approval, audit or direct database writes.
```

Core rule:

```text
Human owns goals and final decisions.
Agents own execution.
SciPal owns evidence, ledger, audit and state.
Arbitration owns conflict decisions — and does not depend on any Agent.
```

---

## 2. Current architecture

| Layer | Responsibility | Key modules |
|---|---|---|
| Interaction | Human UI and orchestration | `frontend/`, `routes/` |
| Protocol | MCP boundary | `mcp_server/` |
| External agent runtime | Optional DSH or other MCP/HTTP client; orchestration, tools, scheduled maintenance | external DSH; `mcp_server/` |
| Workbench | Research surfaces | `services/search/`, `services/review/` |
| Evidence | Claims and provenance | `claims` schema, `services/claims/` |
| Publication | Artifacts and renditions | `publication` schema, `services/artifacts/` |
| Arbitration | Conflict cases and decisions | `arbitration` schema, `services/arbitration/` |
| Harness | Trials, snapshots, assertions, trace | `harness` schema, `services/harness/` |
| Bio platform | Tool contracts, RAG instances, validation, execution, incidents | `services/runtime/`, `services/rag_engine/`, `services/experiments/` |
| Agents | Plugin contracts and registry | `services/agents/` |
| Platform | Audit, outbox, auth, tenancy | `services/governance/`, `services/db/` |
| Data | PostgreSQL 16 + pgvector | `deploy/sql/` |

The runtime path is `Browser / Web UI -> SciPal API`; MCP is an optional
external boundary. DSH is not a runtime dependency and is not required for
SciPal workers, Bio runs, review, or audit.

Schemas:

```text
claims
publication
arbitration
harness
public
auth
lib_ws_default
```

---

## 3. Independent arbitration

Arbitration is a first-class bounded context, not a feature of a RAG agent.

```text
Agent / Claim
  -> normalized EvidencePosition
  -> ArbitrationCase
  -> ArbitrationDecision
  -> optional ArbitrationFeedback
```

Guarantees:

```text
arbitration core does not import claims / review / agents
agents never write arbitration tables directly
legacy claim ticket writes are disabled in code and by DB trigger
human approval remains required for formal decisions
```

See [Arbitration-Independence.md](docs/architecture/Arbitration-Independence.md).

---

## 4. Agent plugin model

Every new capability can be an Agent plugin without modifying the arbitration core.

```text
AgentManifest
  identity, schemas, engine, execution adapter,
  adjustable parameters, arbitration policy

AgentResult
  subject, actual output, evidence refs, artifacts, metrics, trace

ArbitrationIntake
  validates and translates AgentResult into an ArbitrationCase
```

Contract design: [Agent-Contracts-Design.md](docs/architecture/Agent-Contracts-Design.md).

Current reference vertical:

```text
reference_clustering
  resolution=0.8 -> clusters=4
  -> arbitration case
  -> feedback resolution=1.0
  -> rerun -> clusters=5
```

This is a reference vertical, not a production bioinformatics agent.

---

## 5. Harness

Harness is a controlled test bench, not the whole system.

```text
Harness
  ├─ TrialService
  ├─ SnapshotStore
  ├─ AssertionEvaluator
  ├─ TraceStore
  ├─ TrialRunner (local)
  └─ MCP gateway (8 tools / 4 resource templates)
```

It is used for:

```text
Agent regression
fixture-driven evaluation
trace capture
replay / compare
DSH-side debugging
```

Boundary: [Harness-Boundary-and-MCP-Contract.md](docs/architecture/Harness-Boundary-and-MCP-Contract.md).

---

## 6. Governance

Development is gated, not model-self-certified.

```text
SDD contracts
capability manifest (18 entries)
capability search / reuse declaration
schema ownership guard
exact contract duplicate guard
drift guard
migration lock
300 warn / 500 block per change
200 high-risk stock-module threshold
human merge approval
```

Details:

- [Development Process](docs/en/Development-Process.md)
- [Engineering Governance Gates](docs/en/Engineering-Governance-Gates.md)
- [Module Handbook](docs/en/Module-Handbook.md)

---

## 7. Repository map

```text
api_server_factory.py     Flask app factory
routes/                   HTTP endpoints
services/                 domain services
  search/ review/ claims/ artifacts/
  arbitration/ harness/ agents/
mcp_server/               MCP servers
plugins/                  runtime plugins and adapters
frontend/                 web UI
deploy/sql/               migrations 001–134 + base schemas
tests/                    unit and integration tests
scripts/                  guards, exports, runners
docs/architecture/        architecture decisions
docs/capabilities/        capability manifest
```

Current scale (2026-12-20):

```text
456 endpoint paths
470 route+method
42 blueprint groups
147 locked migrations
18 capability entries
2959 unit/integration tests (70 skipped)
```

---

## 8. Quick start

```bash
# Python environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# PostgreSQL 16 + pgvector, then:
python scripts/migration_status.py --check

# Personal configuration / doctor / smoke
python scripts/config_template.py --check
python scripts/bootstrap_personal.py --init
python scripts/bootstrap_personal.py --doctor
python scripts/bootstrap_personal.py --smoke

# Web
python api_server_factory.py

# Harness MCP (stdio)
python mcp_server/harness_server.py
```

Personal operations: [Personal Runbook](docs/ops/Personal-Runbook.md).
Deployment and recovery: [RUNBOOK.md](docs/RUNBOOK.md).

---

## 9. Status and limits

Implemented:

```text
literature/code RAG
claims and evidence
review and artifacts
independent arbitration
Harness H1–H4
AgentManifest / AgentResult / Intake / Feedback
reference clustering vertical
DSH MCP regression
Bio platform: ToolContract / ToolRelease, separate tool-docs RAG, validation/promotion, signed site execution, incident/repair/checkpoint recovery, readiness/audit reports
Personal baseline: PostgreSQL-only config/bootstrap/doctor, plugin manifests,
ModelGateway boundaries, HITL self-approval marker, PG backup/restore tooling,
code freshness revalidation, Personal UI/runbook, reproducible baseline tag
```

Not implemented yet:

```text
actual Task Scheduler validation / broader bioinformatics agents
production Excel chart Agent
real CADD / WES / GWAS workflows and data
real HPC / cluster / quota / bind-mount validation
B4 instrument computer validation
GUI mount of Harness MCP profile
regex/known-ID free-text identifier detection / actual Task Scheduler validation
full production-dataset PostgreSQL restore timing
```

Non-goals:

```text
not a Harness-only rewrite
not a second evidence ledger
not an autonomous approval system
not for clinical or regulated decisions
```

---

## 10. Design documents

- [Architecture](docs/en/Architecture.md)
- [Arbitration Independence](docs/architecture/Arbitration-Independence.md)
- [Harness Boundary and MCP Contract](docs/architecture/Harness-Boundary-and-MCP-Contract.md)
- [Agent Contracts](docs/architecture/Agent-Contracts-Design.md)
- [Bio Platform Architecture](docs/architecture/Bio-Platform-Architecture.md)
- [Functional Map](docs/architecture/Functional-Map.md)
- [Local CI](docs/ops/local-ci.md)
- [Local PostgreSQL 16 E2E](docs/ops/local-pg-e2e.md)
- [Approval Expiry Sweeper](docs/ops/approval-expiry.md)
- [Parameter Memory Hints and Expiry](docs/ops/parameter-memory-expiry.md)
- [PackageProfile v0](docs/ops/package-profile.md)
- [PackageGraph v0](docs/ops/package-graph.md)
- [Code Intelligence Tools](docs/ops/code-intelligence-tools.md)
- [RefactorPlan v0](docs/ops/refactor-plan.md)
- [Compatibility Gate v0](docs/ops/compatibility-gate.md)
- [Multi-language Sandbox](docs/ops/multi-language-sandbox.md)
- [BioCodeRules v0](docs/ops/bio-code-rules.md)
- [Package Workbench UI](docs/ops/package-workbench.md)
- [Code Provider Port](docs/ops/provider-port.md)
- [Code Intelligence Audit](docs/ops/code-intelligence-audit.md)
- [Code Intelligence Benchmark](docs/ops/code-intelligence-benchmark.md)
- [Code Intelligence Cache](docs/ops/code-intelligence-cache.md)
- [Archify Code Analysis Pilot](docs/ops/archify-pilot.md)
- [Architecture Diagnostics Tool](docs/ops/architecture-diagnostics-tool.md)
- [Code Proposal Gate](docs/ops/code-proposal-gate.md)
- [Canonical JSON Evidence](docs/ops/canonical-evidence.md)
- [Desktop Shell POC](docs/ops/desktop-shell.md)
- [Code Capability Retrospective 2026-12-20](docs/audits/Code-Capability-Retrospective-2026-12-20.md)
- [Audit Chain v2 Design](docs/architecture/Audit-Chain-v2-Design.md)
- [ActionUnit Decision 2026-12-20](docs/architecture/ActionUnit-Decision-2026-12-20.md)
- [Bio Agent Code Boundary Table](docs/architecture/Bio-Agent-Code-Boundary-Table.md)
- [Code Capability Golden Tasks](docs/ops/Code-Capability-Golden-Tasks-2026-12-18.md)
- [DSH ACP Provider Smoke](docs/ops/DSH-ACP-Provider-Smoke-2026-12-18.md)
- [Personal Baseline Plan](docs/plans/2026-12-17-personal-edition-baseline-plan.md)
- [Personal Baseline Completion Review](docs/audits/Personal-Baseline-Completion-Review.md)
- [Personal Baseline Release Note](docs/releases/Personal-Baseline-2026-12-18.md)
- [Personal Runbook](docs/ops/Personal-Runbook.md)
- [PostgreSQL Restore Drill 2026-12-18](docs/ops/PostgreSQL-Restore-Drill-2026-12-18.md)
- [Scanpy Workflow Smoke 2026-12-18](docs/ops/Scanpy-Workflow-Smoke-2026-12-18.md)
- [BioStep Registry Persistence Smoke 2026-12-18](docs/ops/BioStep-Registry-Smoke-2026-12-18.md)
- [Scanpy Worker Install Smoke 2026-12-18](docs/ops/Scanpy-Worker-Install-Smoke-2026-12-18.md)
- [Personal Baseline Architecture SVG](docs/architecture/assets/personal-baseline-architecture.svg)
- [Clinical Translational Data Access and Audit Design (design only)](docs/plans/bio-agent/04-clinical-translational-data-audit-design.md)
- [Research Protocol Review and Execution Audit Design (design only)](docs/plans/bio-agent/05-research-protocol-review-and-execution-audit-design.md)
- [Research Execution Infrastructure and Platform Audit Design (design only)](docs/plans/bio-agent/06-research-execution-infrastructure-and-platform-audit-design.md)
- [Platform Tenancy, Trust and Third-Party Audit Design (design only)](docs/plans/bio-agent/07-platform-tenancy-trust-and-third-party-audit-design.md)
- [Developer, Maintainer and Agent Code Permission Design (design only)](docs/plans/bio-agent/08-developer-maintainer-and-agent-code-permission-design.md)
- [Governance Gates Plan](docs/architecture/Governance-Gates-Plan.md)

License: see [docs/许可证说明.md](docs/许可证说明.md).
