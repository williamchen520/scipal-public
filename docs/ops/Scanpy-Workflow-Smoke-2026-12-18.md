# Scanpy Workflow Smoke — 2026-12-18

> Status: passed
> Adapter: `ScanpyWorkflowAgent` (`agent_id=scanpy_workflow`)
> Environment: Docker + scanpy 1.12.6 + leidenalg

## Environment

```text
image: scipal-app:latest (Python 3.12) + pip packages
scanpy: 1.12.6
leidenalg: installed for the fixed cluster step
script: scripts/scanpy_pbmc3k_step.py
contract: pbmc3k_contract()
```

The host SciPal venv does not contain scanpy, so the smoke ran inside a
throwaway container with `PYTHONPATH=/app`.

## Input

```text
h5ad shape: 200 cells x 600 genes
nonzero entries: 83,905
synthetic sparse matrix; not the real PBMC3K dataset
```

## Execution

```python
ScanpyWorkflowAgent().execute({
    "run_id": "scanpy_smoke_20261218",
    "data_path": "/work/smoke.h5ad",
    "approved_nodes": ["qc", "cluster", "markers"],
    "work_root": "/work/out",
})
```

## Result

```text
agent_id:       scanpy_workflow
status:         completed
step_ids:
  load, qc, filter, normalize, hvg, pca, neighbors, cluster, markers
artifact_count: 9
output_path:    /work/out/markers/markers.h5ad
elapsed:        211.62 s (container execution, includes Python startup)
output_sha256:  a15b87e836439b13243d3f381b1c90d7b658036aa72458fb469ac2df42691f34
```

The last step produced marker groups:

```text
clusters: 0..9
top markers include:
  cluster 0: G595, G342, G266, G519, G392
  cluster 9: G236, G94, G393, G343, G491
```

## Real PBMC3K dataset run

```text
download: scanpy.datasets.pbmc3k()
raw shape: 2700 cells x 32738 genes
download time: 13.46 s
agent: scanpy_workflow
approved_nodes: qc, cluster, markers
status: completed
steps: load, qc, filter, normalize, hvg, pca, neighbors, cluster, markers
final shape: 2638 cells x 1838 genes
artifact_count: 9
elapsed: 329.67 s
output_sha256: e487290012688429e0d61bdf9b64ec3d63d14ce53f175fdd3278d24a467724a4
```

Marker evidence from the real run:

```text
cluster 0: LTB, IL32, CD2, GIMAP7, HINT1
cluster 2: CD79A, CD79B, HLA-DPB1, HLA-DQA1, MS4A1
cluster 7: HLA-DPA1, HLA-DPB1, HLA-DRB1, HLA-DQA1, CST3
cluster 8: PPBP, NRGN, GPX1, PF4, SDPR
```

## Boundary

```text
This validates the fixed PBMC3K contract, human-gate approval via
approved_nodes, real scanpy step execution and h5ad checkpoints.
Both a synthetic h5ad and the real PBMC3K dataset were executed.
It does not run the full workflow through a persistent BioRun/BioStep
registry or production scheduler.
The scanpy environment is still outside the default host venv.
```

## Reproduce (outline)

```text
1. start a throwaway Python 3.12 container with the repo mounted
2. pip install scanpy leidenalg
3. create a sparse synthetic h5ad or load scanpy.datasets.pbmc3k()
4. run ScanpyWorkflowAgent with SCIPAL_SCANPY_PYTHON and PYTHONPATH=/app
5. require status=completed and all nine step ids
6. remove the container and temp files
```
