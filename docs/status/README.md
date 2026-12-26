# SciPal Status, Limits and Verification

> Last updated: 2026-12-26. This page holds delivery evidence that used to be duplicated in the README.

## Release status

```text
Personal Edition baseline: personal-baseline-2026-12-18 (7fcb834e)
Engineering governance: E1–E16 complete, PR #2151–#2166
Default tests: 2,892, OK (skipped=0)
Final local gate: LOCAL_MERGE_GATE_OK
```

## Personal Edition delivery status

**Actual delivery status** (see [completion review](../audits/Personal-Baseline-Completion-Review.md)):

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

## Scale snapshot

Current scale (2026-12-20):

```text
456 endpoint paths
470 route+method
42 blueprint groups
147 locked migrations
18 capability entries
2892 unit/integration tests (0 skipped)
```

---

## Implemented, limits and non-goals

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

## Verification and history

- [Engineering retrospective](../plans/2026-12-26-engineering-retrospective.xlsx)
- [Personal Baseline Completion Review](../audits/Personal-Baseline-Completion-Review.md)
- [Personal Baseline Release Note](../releases/Personal-Baseline-2026-12-18.md)
- [Personal Runbook](../ops/Personal-Runbook.md)
- [PostgreSQL Restore Drill 2026-12-18](../ops/PostgreSQL-Restore-Drill-2026-12-18.md)
- [Architecture diagrams](../architecture/README.md)
- [Full documentation index](../README.md)
