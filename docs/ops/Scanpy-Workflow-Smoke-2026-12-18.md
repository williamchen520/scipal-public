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

## Boundary

```text
This validates the fixed PBMC3K contract, human-gate approval via
approved_nodes, real scanpy step execution and h5ad checkpoints.
It does not use the real PBMC3K dataset and does not run the full workflow
through a persistent BioRun/BioStep registry or production scheduler.
The scanpy environment is still outside the default host venv.
```

## Reproduce (outline)

```text
1. start a throwaway Python 3.12 container with the repo mounted
2. pip install scanpy leidenalg
3. create a sparse synthetic h5ad
4. run ScanpyWorkflowAgent with SCIPAL_SCANPY_PYTHON and PYTHONPATH=/app
5. require status=completed and all nine step ids
6. remove the container and temp files
```
