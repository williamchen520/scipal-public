"""S3.0: fixed PBMC3K Scanpy workflow contract."""

from __future__ import annotations

import hashlib
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "scanpy_pbmc3k_step.py"


def _digest() -> str:
    if not SCRIPT.exists():
        return ""
    return "sha256:" + hashlib.sha256(SCRIPT.read_bytes()).hexdigest()


def pbmc3k_contract() -> dict:
    digest = _digest()
    release = "scanpy-pbmc3k@0.1.0"
    nodes = [
        ("load", {}, "none", True),
        ("qc", {}, "review_after", True),
        ("filter", {"min_genes": {}, "min_cells": {}, "max_genes": {}, "pct_mito": {}}, "none", True),
        ("normalize", {"target_sum": {}}, "none", True),
        ("hvg", {"min_mean": {}, "max_mean": {}, "min_disp": {}}, "none", True),
        ("pca", {"n_comps": {}}, "none", True),
        ("neighbors", {"n_neighbors": {}, "n_pcs": {}}, "none", True),
        ("cluster", {"resolution": {}, "random_state": {}}, "review_after", True),
        ("markers", {"method": {}, "top_n": {}}, "review_after", True),
    ]
    params = {
        "filter": {"min_genes": 200, "min_cells": 3, "max_genes": 2500, "pct_mito": 5},
        "normalize": {"target_sum": 10000},
        "hvg": {"min_mean": 0.0125, "max_mean": 3, "min_disp": 0.5},
        "pca": {"n_comps": 50},
        "neighbors": {"n_neighbors": 10, "n_pcs": 40},
        "cluster": {"resolution": 1.0, "random_state": 0},
        "markers": {"method": "wilcoxon", "top_n": 5},
    }
    return {
        "mode": "stepwise",
        "nodes": [
            {
                "node_id": node_id,
                "code_release_id": release,
                "code_digest": digest,
                "entrypoint": "scripts/scanpy_pbmc3k_step.py",
                "params_schema": schema,
                "params": params.get(node_id, {}),
                "gate_policy": gate,
                "checkpoint": checkpoint,
            }
            for node_id, schema, gate, checkpoint in nodes
        ],
        "edges": [
            {"from": nodes[index][0], "to": nodes[index + 1][0]}
            for index in range(len(nodes) - 1)
        ],
    }
