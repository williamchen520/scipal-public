# Bio Execution Site Contract

> Version: 1.0  
> Date: 2026-12-15  
> Status: proposed B0 contract; no runtime implementation yet  
> Related: `docs/adr/ADR-007-bio-execution-topology.md`, `docs/plans/bio-agent/00-execution-plan.md`  
> Scope: ExecutionSite / DataAsset / SiteRunner / locality

## 1. Purpose

Define where bioinformatics work executes and how data locality is enforced. The contract exists because analyses differ by assay, resource, reference data, scheduler, and the location of raw data.

## 2. Principles

```text
1. Data stays where it is unless policy explicitly allows transfer.
2. Scheduling prefers the DataAsset.site_id.
3. SiteRunner is not DSH and does not hold the agent loop.
4. Raw data is not uploaded to the control plane by default.
5. Site policy is fail-closed.
6. ExecutionSite is a capability record, not a promise that every tool exists there.
```

## 3. ExecutionSite

```json
{
  "site_id": "site_lab_flow_01",
  "workspace_id": "ws_default",
  "kind": "instrument_pc",
  "trust_zone": "lab",
  "runner_kind": "instrument",
  "status": "online",
  "capabilities": {
    "cpu": {"cores": 8},
    "memory_gb": 32,
    "gpu": {"count": 0, "cuda": ""},
    "disk_gb": 512,
    "container": "docker",
    "scheduler": "none"
  },
  "data_mounts": [
    {"mount_id": "raw_flow", "path": "D:/flow/raw", "mode": "ro", "site_local": true}
  ],
  "allowed_data_classes": ["raw", "mixed"],
  "allowed_tool_ids": ["flow.qc@1.0.0"],
  "egress_policy": "artifact_only",
  "last_heartbeat_at": "2026-12-15T12:00:00Z"
}
```

Field rules:

```text
site_id              stable within workspace
kind                 workstation | edge_lab | instrument_pc | server | hpc
trust_zone           local | lab | hospital | institutional | cloud
runner_kind          local | nextflow | slurm | tes | instrument
capabilities         advertised hardware/runtime; must not be treated as authorization
data_mounts          site-local read-only paths; never secret-bearing
allowed_data_classes what this site may read
allowed_tool_ids     optional tool allowlist; absent means site administrator policy applies
egress_policy        raw_never | artifact_only | public_only | allow_by_policy
status               enrolling | online | degraded | offline | disabled
```

## 4. DataAsset

```json
{
  "data_asset_id": "data_...",
  "workspace_id": "ws_default",
  "site_id": "site_lab_flow_01",
  "path": "D:/flow/raw/run_001",
  "uri": "site://site_lab_flow_01/raw/run_001",
  "sha256": "sha256:...",
  "size_bytes": 123456789,
  "data_class": "raw",
  "assay": "flow_cytometry",
  "organism": "human",
  "governance": {
    "consent": "deidentified",
    "license": "internal",
    "retention": "standard",
    "usage_policy": "analysis_only"
  },
  "sample_metadata": {"panel": "panel_a", "sample_count": 12},
  "provenance": {"source": "instrument_export", "captured_by": "operator_1"},
  "lineage": {"parent_assets": [], "derived_by_assets": []},
  "status": "available"
}
```

Rules:

```text
1. A DataAsset is bound to exactly one site.
2. raw/mixed metadata may be registered, but raw payload bytes never enter the control plane.
3. sample_metadata must be redacted; no raw PHI or secrets.
4. sha256 is required for registered immutable files; directory assets must define a manifest hash.
5. lineage is append-only.
6. a DataAsset with data_class raw requires site-local execution unless an explicit transfer policy exists.
```

## 5. SiteRunner

SiteRunner is a small trusted component installed near data. It is not DSH, not a plugin, and not an agent.

```text
SiteRunner
  enrollment token / site identity
  outbound-only connection to SciPal
  signed job bundle verification
  read-only data mounts
  local scratch
  immutable ToolRelease image digest
  artifact manifest upload
  no raw data upload
```

Job bundle:

```json
{
  "run_id": "run_...",
  "site_id": "site_lab_flow_01",
  "plan_hash": "sha256:...",
  "tool_release_id": "flow.qc@1.0.0",
  "image_digest": "sha256:...",
  "parameters": {},
  "input_data_assets": ["data_..."],
  "output_contract": {
    "manifest_path": "result.json",
    "artifacts": ["artifacts[]"],
    "upload_policy": "artifact_only"
  },
  "lease": {
    "attempt": 1,
    "expires_at": "2026-12-15T12:05:00Z"
  },
  "bundle_signature": "ed25519:..."
}
```

SiteRunner must:

```text
verify bundle signature and plan_hash before execution
reject unknown tool_release/image_digest
mount inputs read-only
write only to assigned scratch/output directory
send ExecutionObservation with stable sequence numbers
send artifact manifest and sha256 after upload
never expose arbitrary shell
never accept a job that violates site data policy
```

## 6. Locality and scheduling

```text
SitePolicy.mode = require | prefer | allow
require: run must execute at the specified site; otherwise fail
prefer:  try specified site first; use an allowed alternative only with policy
allow:   any compatible site, but raw data locality still wins
```

Stable failures:

```text
site_unavailable
site_unreachable
policy_denied
data_locality_denied
data_class_denied
image_unavailable
resource_insufficient
site_allowlist_denied
```

The scheduler must not silently copy raw data to another site.

## 7. Instrument computer

For flow cytometry and similar instrument computers:

```text
DataAsset.site_id = instrument site
SiteRunner = outbound-only local component
raw files remain local
QC/chart/report artifacts may be uploaded
metadata is registered, not the raw matrix
```

If the instrument cannot run a SiteRunner, supported alternatives are:

```text
shared read-only directory + controlled import job
signed offline medium import with manifest
vendor-local API or SQLite export
```

Direct DSH SSH into the instrument is not allowed.

## 8. Invariants

```text
1. No raw data transfer without explicit policy.
2. No execution at a site without an allowlisted tool release and data class.
3. No site runner may read a mount not declared in its site record.
4. No arbitrary shell is a valid job bundle.
5. PlanHash and image_digest are rechecked at the site.
6. Every job has a lease and an attempt number.
7. SiteRunner never writes SciPal evidence/claim tables.
```

## 9. Non-goals

```text
automatic cloud VM provisioning
automatic data movement
multi-tenant site federation beyond current workspace
GPU scheduling policy beyond capability advertisement
```
