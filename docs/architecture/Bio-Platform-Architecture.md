# SciPal Bio Platform Architecture

> Date: 2026-12-19
> Scope: Bio tool contracts, domain-separated RAG instances, validation/promotion, execution, incident/repair and operational audit.
> Status: K0–K6.5 core implemented; K7 local acceptance in progress; CodeAuthoring and ToolRelease promotion chain implemented. DSH is an optional external agent/provider, not a runtime dependency. External CADD/WES/GWAS, real HPC and B4 instrument validation are `deferred_external`.

## 1. Overview

![Bio platform architecture overview](assets/bio-platform-overview.svg)

The Bio platform is not a single bioinformatics pipeline. It keeps four things separate:

```text
Tool knowledge        ToolContract + ToolRelease
Retrieval             separate RAG instances, one shared engine template
Execution             local/site adapter + signed SiteJob + HPC/fake scheduler
Validation/audit      L1/L2/L3, computed evidence, incident/repair, report
```

## 2. Detailed view

![Bio platform detailed architecture](assets/bio-platform-detailed.svg)

Key boundaries:

```text
Human owns goals, review, approval, sign-off and incident closure.
Optional external agent runtimes (for example DSH, over MCP/HTTP) can inspect,
propose repairs and submit evidence, but cannot self-approve. They are not
runtime dependencies: SciPal's runtime orchestrator and workers continue
without them.
ToolContract is inspected once, approved, frozen, then reused by runs.
Tool docs and papers are different RAG instances:
  same engine code
  separate DB / schema / tables / index / provider / retrieval route
```

## 3. Plane and module map

| Plane | Responsibility | Code / data surface |
|---|---|---|
| Interaction | Human approval, review, reports | `frontend/`, `routes/bio.py`, `routes/rag_control.py` |
| Orchestration | Optional external agent runtime (DSH or another MCP/HTTP client); SciPal runtime orchestrator/workers independent | `mcp_server/`, `services/runtime/`; DSH external |
| Tool knowledge | contracts, inspector, docs/literature evidence | `services/runtime/tool_contracts.py`, `tool_inspector.py`, `services/rag_engine/` |
| Execution | adapters, site jobs, signed bundles, HPC | `services/runtime/*_runner.py`, `site_jobs.py`, `site_bundle.py`, `site_runner_client.py` |
| Validation | sampling, sensitivity, promotion, L3 | `services/runtime/bio_validation.py`, `bio_sampling.py`, `validation_policy.py` |
| Audit/knowledge loop | claim evidence, review, incident/repair, readiness | `services/runtime/bio_evidence.py`, `bio_incidents.py`, `platform_readiness.py` |
| Data | independent PostgreSQL databases/schemas | `scipal_core`, `scipal_tool_docs`, literature/docs stores |

## 4. RAG instance separation (D-RAG-001)

```text
RagEngine code (shared template)
  ├─ literature instance
  │    independent DB / tables / index / provider
  │    route: evidence_search
  └─ tool_docs instance
       independent DB / tables / index / provider
       route: tool_doc_search
```

The platform may have a shared gateway and evidence envelope, but it must not merge scores or share tables across instances. `docs_rag` / internal docs are not used as the tool-doc corpus.

## 5. Execution and validation gates

```text
ToolRelease (approved) + ToolContract (approved, frozen hash) + PlanRevision
  -> run admission
  -> adapter plan (CLI / Python / Nextflow)
  -> signed SiteJob bundle
  -> SiteRunner / outbound SiteRunnerClient
  -> HPC or fake scheduler
  -> checkpoint / metrics / artifacts
```

Validation flow:

```text
L1 sampling / sensitivity
  -> L2 validation (code digest + plan hash + contract hash + tool identity)
  -> human promotion
  -> L3 admission
  -> reuse without re-inspection
```

## 5.1 Code capability and promotion

```text
Task + CodeRAG evidence
  -> CodeAuthoringProvider.analyze / propose / propose_tests / repair
  -> CodeProposal
       files / citations / effective parameters
       critical parameters / hidden critical flags
  -> CodeWorkspace candidate derivation (test_status=not_run)
  -> sandbox tests + signed attestation
  -> human-gated ToolRelease draft creation
       freezes derivation status=candidate -> approved
  -> separate ToolRelease approval / promotion
```

Effective parameters are extracted from Python, Nextflow, R, shell, YAML and
Snakemake proposals. Hidden critical constants are flagged. Providers
(including the optional DSH ACP provider) only propose; they cannot execute
generated code, write production files or approve promotion.

## 6. Human and failure boundaries

```text
Human / reviewer / approver: separate records where required
Agent: submit + diagnose + propose, never self-approve
Failure: ExecutionIncident -> RepairRecord -> human approval
Recovery: checkpoint resume creates a new run; old run is preserved
Closure: rerun completed OR explicit closure reason
```

Incident classification distinguishes transient infrastructure, resource, deterministic code, data, QC, input/contract and unknown failures. Simulation incidents are explicitly marked and excluded from readiness.

## 7. External validation boundary

These are not available in the local environment and are explicitly `deferred_external`:

```text
CADD binary / data
WES / GWAS tools and data
real HPC / cluster / quota / bind mounts
B4 instrument computer
real clinical/regulated decision validation
```

They are not counted as passed and not counted as local readiness blockers.

## 8. Related plans and decisions

- [Platform execution plan](../plans/bio-agent/03-bio-platform-knowledge-execution-plan.md)
- [RAG engine decision correction](../plans/bio-agent/03a-rag-engine-decision-correction.md)
- [Scanpy validation plan](../plans/bio-agent/02-scanpy-workflow-validation-plan.md)
- [Execution and platform plan](../plans/bio-agent/00-execution-plan.md)
- [Clinical translational data access and audit design (design only)](../plans/bio-agent/04-clinical-translational-data-audit-design.md)
- [Research protocol review and execution audit design (design only)](../plans/bio-agent/05-research-protocol-review-and-execution-audit-design.md)
- [Research execution infrastructure and platform audit design (design only)](../plans/bio-agent/06-research-execution-infrastructure-and-platform-audit-design.md)
- [Platform tenancy, trust and third-party audit design (design only)](../plans/bio-agent/07-platform-tenancy-trust-and-third-party-audit-design.md)
- [Developer, maintainer and agent code permission design (design only)](../plans/bio-agent/08-developer-maintainer-and-agent-code-permission-design.md)
