# ADR-007: Bio execution topology and DSH adapter boundary

- Date: 2026-12-15
- Status: proposed
- Related: `docs/plans/bio-agent/00-execution-plan.md`,
  `docs/contracts/bio-execution-site-contract.md`,
  `docs/contracts/bio-case-taskgraph-code-contract.md`,
  `docs/contracts/bio-dsh-adapter-contract.md`,
  `docs/adr/ADR-005-bio-run-contract.md`,
  `docs/adr/ADR-006-computed-evidence-and-arbitration.md`
- Scope: B0 contract decision; no runtime implementation in this ADR

## Context

Bioinformatics analyses are diverse and cannot all run on the SciPal host.
Raw data may live on a workstation, a server, an HPC cluster, or the computer
attached to a laboratory instrument. Research also requires code changes:
plotting, feature engineering, unpacking a package, or modifying an algorithm.

The investigation of BGI's iGeneT Pro, GeneT Agent, DSH-Science and
DCS-Harness produced one consistent pattern:

```text
DSH / Bio Agent
  planning, coding, explanation, UI
        |
SciPal
  case, task graph, run, evidence, arbitration, audit
        |
Execution site
  SiteRunner near the data
```

DCS-Harness explicitly treats DSH as a planner/mentor and delegates computation
to DCS. DSH-Science contributes concrete quality mechanisms: frozen plans,
execution observations, artifact provenance and task-graph validation. Neither
should be copied wholesale: their local `.dsh` state, direct SSH and
vendor-specific cloud coupling are not a multi-tenant control plane.

## Decision

### 1. Four layers, one authority

```text
DSHAdapter / Bio Agent   plans and edits code; no production authority
SciPal Bio Control Plane cases, task graphs, runs, sites, evidence, audit
SiteRunner               executes signed immutable bundles near data
Human                    approves high-impact parameters, promotion, result, claim
```

DSH is not a production runner and is not the source of truth. SciPal owns run,
case, plan-hash, evidence and report state. A DSH disconnect must not stop a
run.

### 2. Data locality first

An `ExecutionSite` models workstation, edge lab, instrument PC, server or HPC.
A `DataAsset` is bound to one site and has data_class, governance and lineage.
The scheduler prefers the data site and fails closed with stable locality
errors. Raw data does not move to the control plane by default.

### 3. Instrument data is a first-class site

Flow cytometry and similar instrument computers use an outbound-only
SiteRunner. Raw files stay local; metadata, QC, charts and reports may be
uploaded according to policy. DSH must not SSH into an instrument.

### 4. Production only accepts ToolRelease

```text
CodeSnapshot -> CodeWorkspace (DSH) -> CodeDerivation -> ToolRelease
```

DSH may search, unpack, modify algorithms, add wrappers and run tests in a
CodeWorkspace. Production runs may only reference an approved, immutable
ToolRelease with image_digest, source snapshot, derivation, license, SBOM and
test/build reports. Production code is never edited in place.

### 5. Case and TaskGraph are above Run

A `BioCase` groups context, data, task graph, runs, artifacts, evidence and
reports. A `TaskGraph` replaces the linear plan. A frozen `PlanHash` is
referenced by every run. A rerun creates a new RunVersion and preserves
history. Reports are assembled from authoritative case/run/artifact/evidence
records and require human signoff for formal use.

### 6. DSH adapter is thin and constrained

`DSHAdapter` uses SciPal APIs/MCP only. It has no site SSH credential, no
production data DSN and no arbitrary shell escape hatch. It cannot approve its
own task graph or promote its own ToolRelease. Model review is a ReviewRecord
and evidence input, never an authority.

### 7. Independent review and resume

Independent reviewers may create ReviewRecords. SciPal owns execution
observation, leases, retries and resume. DSH may render observations but cannot
fabricate them. "Self-optimization" is a controlled feedback loop that creates
a new parameter/task-graph version and returns to human/arbitration.

### 8. ADR-005 adjustment

ADR-005 listed `dsh` as a runner_kind. This ADR removes that ambiguity: DSH is
an orchestration/coding client, not a BioRunner. Production runner kinds remain
`nextflow | tes | slurm | local`; SiteRunner adapters map to those kinds.

## Consequences

Immediate (B0):

```text
ExecutionSite / DataAsset / SiteRunner contract
BioCase / TaskGraph / Report / PlanHash / RunVersion contract
CodeSnapshot / CodeWorkspace / CodeDerivation / ToolRelease contract
DSHAdapter / ExecutionObservation / ReviewRecord contract
```

Subsequent phases:

```text
B1 site/data registry + locality scheduler
B2 SiteRunner workstation/local/server
B3 HPC adapter
B4 instrument site (flow cytometry)
B5 code library ingestion/search
B6 DSH CodeWorkspace
B7 ToolRelease promotion
B8 case/run/evidence/report integration
B9 evaluation
```

The contracts are additive; existing `experiment_runs`, ToolRegistry, artifact
manifest, computed evidence and arbitration remain the reuse base.

## Alternatives rejected

```text
all compute on the SciPal host
DSH as the production runner
mutating production images in place
raw data upload by default
DSH-local .dsh files as authority
one-shot approval with no per-node gate for high-impact transitions
vendor-specific dcs_cli-style escape hatch
```

## Not in scope

```text
runtime code or migrations in B0
actual cloud provisioning
clinical automatic conclusions
C-001 CodeRAG zero-cross-db
support UI
```
