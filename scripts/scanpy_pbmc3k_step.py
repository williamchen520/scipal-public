#!/usr/bin/env python3
"""Fixed, auditable Scanpy PBMC3K demo step.

This script is intentionally not a general shell/Python executor. It accepts
one of the fixed step names below and writes an h5ad checkpoint plus metrics.
Run it with the dedicated Scanpy environment, not the main SciPal venv.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import scanpy as sc


def _sha256(path: Path) -> str:
    if not path.exists():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load(args: argparse.Namespace):
    if args.step == "load":
        if args.data_path:
            source = Path(args.data_path).expanduser()
            if source.exists():
                return sc.read_h5ad(source)
        return sc.datasets.pbmc3k()
    if not args.input:
        raise ValueError("--input is required for this step")
    return sc.read_h5ad(args.input)


def _ensure_qc_columns(adata):
    if "mt" not in adata.var:
        adata.var["mt"] = adata.var_names.str.startswith("MT-")
    if "n_genes_by_counts" not in adata.obs:
        sc.pp.calculate_qc_metrics(adata, qc_vars=["mt"], percent_top=None, log1p=False, inplace=True)
    return adata


def run(args: argparse.Namespace):
    params = json.loads(args.params or "{}")
    adata = _load(args)
    before = {"n_obs": int(adata.n_obs), "n_vars": int(adata.n_vars)}
    metrics = {"step": args.step, "before": before}

    if args.step == "load":
        metrics["source"] = "file" if args.data_path and Path(args.data_path).exists() else "scanpy.datasets.pbmc3k"
        metrics["source_sha256"] = _sha256(Path(args.data_path)) if args.data_path else ""
    elif args.step == "qc":
        adata = _ensure_qc_columns(adata)
        metrics["median_genes_per_cell"] = float(adata.obs["n_genes_by_counts"].median())
        metrics["median_counts_per_cell"] = float(adata.obs["total_counts"].median())
        metrics["median_pct_mito"] = float(adata.obs["pct_counts_mt"].median())
    elif args.step == "filter":
        adata = _ensure_qc_columns(adata)
        sc.pp.filter_cells(adata, min_genes=int(params.get("min_genes", 200)))
        sc.pp.filter_genes(adata, min_cells=int(params.get("min_cells", 3)))
        adata = adata[adata.obs["n_genes_by_counts"] < int(params.get("max_genes", 2500)), :].copy()
        adata = adata[adata.obs["pct_counts_mt"] < float(params.get("pct_mito", 5)), :].copy()
        metrics["after"] = {"n_obs": int(adata.n_obs), "n_vars": int(adata.n_vars)}
        metrics["removed_cells"] = int(before["n_obs"] - adata.n_obs)
    elif args.step == "normalize":
        sc.pp.normalize_total(adata, target_sum=float(params.get("target_sum", 10000)))
        sc.pp.log1p(adata)
    elif args.step == "hvg":
        sc.pp.highly_variable_genes(
            adata,
            min_mean=float(params.get("min_mean", 0.0125)),
            max_mean=float(params.get("max_mean", 3)),
            min_disp=float(params.get("min_disp", 0.5)),
        )
        metrics["n_hvg"] = int(adata.var["highly_variable"].sum())
        metrics["after"] = {"n_obs": int(adata.n_obs), "n_vars": int(adata.n_vars)}
    elif args.step == "pca":
        if "highly_variable" not in adata.var:
            raise ValueError("pca requires hvg checkpoint")
        adata = adata[:, adata.var["highly_variable"]].copy()
        sc.pp.scale(adata, max_value=10)
        sc.tl.pca(adata, n_comps=int(params.get("n_comps", 50)), svd_solver="arpack", random_state=0)
        metrics["n_pcs"] = int(adata.obsm["X_pca"].shape[1])
        metrics["after"] = {"n_obs": int(adata.n_obs), "n_vars": int(adata.n_vars)}
    elif args.step == "neighbors":
        if "X_pca" not in adata.obsm:
            raise ValueError("neighbors requires pca checkpoint")
        n_pcs = int(params.get("n_pcs", 40))
        sc.pp.neighbors(adata, n_neighbors=int(params.get("n_neighbors", 10)), n_pcs=n_pcs, random_state=0)
        metrics["n_neighbors"] = int(params.get("n_neighbors", 10))
        metrics["n_pcs"] = n_pcs
    elif args.step == "cluster":
        if "neighbors" not in adata.uns:
            raise ValueError("cluster requires neighbors checkpoint")
        sc.tl.leiden(adata, resolution=float(params.get("resolution", 1.0)),
                     random_state=int(params.get("random_state", 0)), key_added="leiden")
        clusters = sorted(adata.obs["leiden"].unique().tolist(), key=lambda item: int(item))
        metrics["n_clusters"] = len(clusters)
        metrics["clusters"] = clusters
    elif args.step == "markers":
        if "leiden" not in adata.obs:
            raise ValueError("markers requires cluster checkpoint")
        sc.tl.rank_genes_groups(adata, "leiden", method=str(params.get("method", "wilcoxon")))
        top_n = int(params.get("top_n", 5))
        markers = {}
        for group in adata.obs["leiden"].unique().tolist():
            markers[str(group)] = list(adata.uns["rank_genes_groups"]["names"][str(group)][:top_n])
        metrics["top_markers"] = markers
    else:
        raise ValueError(f"unsupported step: {args.step}")

    output = Path(args.output).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    adata.write_h5ad(output)
    metrics["after"] = metrics.get("after") or {"n_obs": int(adata.n_obs), "n_vars": int(adata.n_vars)}
    metrics["output_sha256"] = _sha256(output)
    metrics_path = Path(args.metrics).expanduser()
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", required=True)
    parser.add_argument("--input", default="")
    parser.add_argument("--data-path", default="")
    parser.add_argument("--output", required=True)
    parser.add_argument("--metrics", required=True)
    parser.add_argument("--params", default="{}")
    args = parser.parse_args()
    try:
        run(args)
    except Exception as exc:
        print(json.dumps({"ok": False, "step": args.step, "error": str(exc)}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
