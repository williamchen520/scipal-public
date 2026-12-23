# Scanpy PBMC3K Real-Data Case

> Date: 2026-12-23  
> Scope: real public PBMC3K dataset through the fixed Scanpy workflow  
> Status: original validation + fresh container revalidation  
> Source: `docs/ops/Scanpy-Workflow-Smoke-2026-12-18.md`

## Why this case matters

The Code Workbench Hero Case proves that a plausible code proposal can fail a
real test. This Scanpy case proves that the same trust path can run a real
public biological dataset through a fixed, auditable workflow.

```text
not only:
  “the code looks plausible”

but also:
  “real data went through the approved steps and produced recorded artifacts”
```

## Fixed workflow

```text
load -> qc -> filter -> normalize -> hvg -> pca -> neighbors -> cluster -> markers
```

Human approval was required for the workflow nodes; the agent could not
self-approve.

## Real PBMC3K run

```text
dataset: scanpy.datasets.pbmc3k()
raw shape: 2,700 cells x 32,738 genes
download time: 13.46 s
status: completed
final shape: 2,638 cells x 1,838 genes
artifact count: 9
elapsed: 329.67 s
output_sha256: e487290012688429e0d61bdf9b64ec3d63d14ce53f175fdd3278d24a467724a4
```

Recorded marker evidence:

```text
cluster 0: LTB, IL32, CD2, GIMAP7, HINT1
cluster 2: CD79A, CD79B, HLA-DPB1, HLA-DQA1, MS4A1
cluster 7: HLA-DPA1, HLA-DPB1, HLA-DRB1, HLA-DQA1, CST3
cluster 8: PPBP, NRGN, GPX1, PF4, SDPR
```

The run used:

```text
Docker
scanpy 1.12.6
leidenalg
scripts/scanpy_pbmc3k_step.py
pbmc3k_contract()
```

## Fresh container revalidation

On 2026-12-23 the fixed workflow was rerun in a throwaway `scipal-app:latest`
container with `scanpy==1.12.6` and `leidenalg`. The input was the cached
`data/pbmc3k_raw.h5ad` (5,855,727 bytes), so this is a fresh execution, not a
fresh dataset download.

```text
container exit: 0
status: completed
final shape: 2,638 cells x 1,838 genes
artifact count: 9
output_sha256: e487290012688429e0d61bdf9b64ec3d63d14ce53f175fdd3278d24a467724a4
```

The same marker groups were produced. This repeats the previous result and
confirms that the fixed contract is deterministic with the cached input.

## Boundary

```text
This validates the fixed PBMC3K contract, human-gate approval,
real scanpy execution and h5ad checkpoint artifacts.

It does not validate:
  a persistent BioRun/BioStep registry
  production scheduler
  clinical or regulatory use
  the full external HPC path
```

The Scanpy environment is still outside the default host venv.

## Story use

```text
Code Workbench Hero Case:
  a plausible coding proposal is caught by tests

Scanpy PBMC3K Case:
  a real dataset goes through trusted steps and checkpoints

Together:
  SciPal checks both the artifact and the process.
```

## Reproduction reference

See [Scanpy-Workflow-Smoke-2026-12-18.md](Scanpy-Workflow-Smoke-2026-12-18.md).
The original validation was recorded on 2026-12-18; this case report is a
narrative consolidation, not a fresh dataset download.
