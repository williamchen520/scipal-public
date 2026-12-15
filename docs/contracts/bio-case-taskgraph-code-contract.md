# Bio Case, TaskGraph, Report and Code Release Contract

> Version: 1.0  
> Date: 2026-12-15  
> Status: proposed B0 contract; no runtime implementation yet  
> Related: `docs/adr/ADR-007-bio-execution-topology.md`, `docs/adr/ADR-005-bio-run-contract.md`  
> Scope: BioCase / TaskGraph / PlanHash / RunVersion / Report / AgentDecisionTrace / CodeSnapshot / CodeWorkspace / CodeDerivation / ToolRelease

## 1. BioCase

A BioCase is the top-level unit for a research or clinical analysis.

```json
{
  "case_id": "case_...",
  "workspace_id": "ws_default",
  "title": "RNA-seq QC",
  "objective": "Assess library quality before DE",
  "assay": "bulk_rna_seq",
  "organism": "human",
  "data_class": "raw",
  "context": {
    "sample_context": {},
    "assay_context": {},
    "redaction": "required"
  },
  "dataset_refs": ["data_..."],
  "task_graph_id": "tg_...",
  "run_ids": ["run_..."],
  "artifact_ids": [],
  "evidence_refs": [],
  "report_ids": [],
  "status": "draft",
  "created_by": "user_...",
  "created_at": "2026-12-15T12:00:00Z"
}
```

Rules:

```text
case_id is stable within workspace
context must be redacted for raw/mixed clinical data
a case may have many runs and many report revisions
a case is not a claim; it is a container for a task graph, runs, evidence and reports
```

## 2. TaskGraph

```json
{
  "task_graph_id": "tg_...",
  "case_id": "case_...",
  "version": 1,
  "plan_hash": "sha256:...",
  "status": "awaiting_review",
  "nodes": [
    {
      "node_id": "n_qc",
      "kind": "tool_call",
      "tool_release_id": "nfcore.rnaseq@3.28.0",
      "parameters": {"aligner": "star_salmon"},
      "input_refs": ["data_..."],
      "output_contract": ["qc_metrics", "multiqc"],
      "depends_on": [],
      "gate": "parameter_set"
    },
    {
      "node_id": "n_human_qc",
      "kind": "human_gate",
      "depends_on": ["n_qc"],
      "gate": "result_acceptance"
    }
  ],
  "edges": [
    {"from": "n_qc", "to": "n_human_qc", "type": "serial"}
  ]
}
```

Node kinds:

```text
tool_call
qc_gate
evidence_query
human_gate
report
```

Edge types:

```text
serial
parallel
feedback
loop
```

Validation invariants:

```text
no dangling dependency
no cycle in serial edges
every input/output is produced or explicitly declared as an external input
a human_gate has a policy and a target subject
a tool_call references an approved ToolRelease
a plan cannot execute while status != approved
```

## 3. PlanHash

`PlanHash` freezes the TaskGraph:

```text
canonical JSON: sort keys, UTF-8, no insignificant whitespace
exclude: plan_hash
hash: sha256:<hex>
```

Rules:

```text
1. every run references plan_hash
2. changing a node, parameter, edge, tool release, or input changes the hash
3. a run must re-check the hash before submit and before collect
4. re-planning creates a new TaskGraph version, not an in-place edit
```

## 4. RunVersion and Run binding

`experiment_runs` remains the production run record (ADR-005). Add:

```text
run_version          integer >= 1
plan_hash            sha256:...
site_id              execution site
data_asset_ids       [] (workspace/site-checked)
tool_release_id      tool_id@version
code_derivation_id   optional
execution_observation_id optional
```

Rules:

```text
a rerun creates a new RunVersion and a new run_id with parent_run_id
history is append-only
run cannot execute a non-approved TaskGraph
run cannot use a ToolRelease that is retired
run must bind the same plan_hash that was approved
```

## 5. Report

```json
{
  "report_id": "report_...",
  "case_id": "case_...",
  "revision": 1,
  "status": "draft",
  "sections": {
    "question": "...",
    "hypothesis": "...",
    "data": "...",
    "methods": "...",
    "findings": "...",
    "limitations": "..."
  },
  "run_ids": ["run_..."],
  "artifact_refs": [],
  "evidence_refs": [],
  "template": "bio-report@1",
  "human_signoff": null,
  "created_at": "2026-12-15T12:00:00Z"
}
```

Rules:

```text
1. report is assembled from case/run/artifact/evidence records, not invented by the agent
2. report revision is monotonic
3. human_signoff is required before formal/clinical use
4. report may be exported as PDF/DOCX/JSON, but internal evidence refs remain
```

## 6. AgentDecisionTrace

```json
{
  "trace_id": "trace_...",
  "case_id": "case_...",
  "actor": "bio_agent",
  "decision_type": "plan | parameter | tool_choice | replan | report",
  "subject_id": "tg_...",
  "input_refs": [],
  "output_refs": [],
  "rationale": "",
  "created_at": "2026-12-15T12:00:00Z"
}
```

Rules:

```text
trace is append-only
trace cannot contain raw PHI or secrets
model confidence is not evidence
```

## 7. CodeSnapshot

```json
{
  "code_snapshot_id": "code_...",
  "workspace_id": "ws_default",
  "source": "github|zenodo|zip|package",
  "repo": "https://github.com/...",
  "commit": "...",
  "package": {"name": "scanpy", "version": "1.10.0"},
  "license": "BSD-3-Clause",
  "sbom": {"format": "cyclonedx", "artifact_id": "artifact_..."},
  "snapshot_path": "code/scanpy/...",
  "created_at": "2026-12-15T12:00:00Z"
}
```

## 8. CodeWorkspace

```text
CodeWorkspace is a DSH-editable sandbox bound to a CodeSnapshot.
It may unpack a package and modify algorithms.
It is not a production tool and does not receive raw production data by default.
```

Rules:

```text
1. all edits are tracked as patch hashes
2. tests and small-data runs are recorded
3. no direct production DB/DSN
4. no direct site SSH
5. no production run may reference CodeWorkspace directly
```

## 9. CodeDerivation

```json
{
  "derivation_id": "deriv_...",
  "workspace_id": "ws_default",
  "base_code_snapshot_id": "code_...",
  "base_tool_release": "scanpy@1.10.0",
  "patch_hash": "sha256:...",
  "reason": "modify doublet filtering",
  "build_recipe": "envs/derivation.yaml",
  "test_report": {"status": "passed", "tests": []},
  "sbom": {"format": "cyclonedx", "artifact_id": "artifact_..."},
  "license_review": "approved",
  "status": "candidate | approved | rejected"
}
```

Rules:

```text
a derivation is a candidate, not a production tool
changing code, dependency, build recipe, or test result creates a new derivation
```

## 10. ToolRelease

```json
{
  "tool_release_id": "flow.qc@1.0.0",
  "tool_id": "flow.qc",
  "version": "1.0.0",
  "status": "active",
  "engine_ref": "nextflow:flow/qc@1.0.0",
  "container_image": "registry.example/flow-qc@sha256:...",
  "image_digest": "sha256:...",
  "entrypoint": "main.nf",
  "source_snapshot_id": "code_...",
  "derivation_id": "deriv_...",
  "parameter_schema": {},
  "input_schema": {},
  "output_schema": {},
  "qc_contract": {},
  "resource_profile": {},
  "license": "MIT",
  "sbom": {"format": "cyclonedx", "artifact_id": "artifact_..."},
  "build_report": {},
  "test_report": {},
  "approval": {"approved_by": "human", "approved_at": "2026-12-15T12:00:00Z"},
  "created_at": "2026-12-15T12:00:00Z"
}
```

Rules:

```text
production evidence may only reference an approved, active ToolRelease
a released image_digest is immutable
license and SBOM are required before production
source_snapshot_id and derivation_id are required for audit
retiring a release does not delete provenance
```

## 11. Invariants

```text
BioCase -> TaskGraph -> Run -> Artifact -> Evidence -> Report
ToolRelease -> CodeSnapshot + CodeDerivation
Run -> PlanHash + ToolRelease + Site + DataAsset
no production run from mutated CodeWorkspace
no claim from unreviewed report
```
