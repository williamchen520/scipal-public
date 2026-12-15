#!/usr/bin/env python3
"""Deterministic L1/L2 sampling for the PBMC3K demo."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import scanpy as sc


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _selected(adata, args):
    rng = np.random.default_rng(int(args.seed))
    labels = np.array(["all"] * int(adata.n_obs), dtype=object)
    if args.tier.upper() != "L1" and args.strata:
        if args.strata == "qc_quartiles":
            if "n_genes_by_counts" not in adata.obs:
                if "mt" not in adata.var:
                    adata.var["mt"] = adata.var_names.str.startswith("MT-")
                sc.pp.calculate_qc_metrics(adata, qc_vars=["mt"], percent_top=None, log1p=False, inplace=True)
            bins = pd.qcut(adata.obs["n_genes_by_counts"].rank(method="first"), q=4, labels=False, duplicates="drop")
            labels = bins.astype(str).to_numpy()
        elif args.strata in adata.obs:
            labels = adata.obs[args.strata].astype(str).to_numpy()
        else:
            raise ValueError(f"strata column not found: {args.strata}")
    indices: list[int] = []
    counts: dict[str, int] = {}
    for label in sorted(set(labels.tolist())):
        group = np.flatnonzero(labels == label)
        if args.tier.upper() == "L1" or not args.strata:
            target = int(args.n_cells or 0)
        else:
            target = max(int(args.n_min or 0), int(round(float(args.fraction or 0) * len(group))))
        target = min(target, len(group))
        if target <= 0:
            continue
        selected = rng.choice(group, size=target, replace=False)
        indices.extend(int(item) for item in selected)
        counts[str(label)] = target
    if not indices:
        raise ValueError("sampling selected zero cells")
    return sorted(set(indices)), counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--tier", default="L1")
    parser.add_argument("--n-cells", type=int, default=0)
    parser.add_argument("--fraction", type=float, default=0.0)
    parser.add_argument("--n-min", type=int, default=0)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--strata", default="")
    args = parser.parse_args()
    source = Path(args.input)
    adata = sc.read_h5ad(source)
    selected, strata_counts = _selected(adata, args)
    sample = adata[selected].copy()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    sample.write_h5ad(output)
    ids = [str(adata.obs_names[index]) for index in selected]
    manifest = {
        "tier": args.tier.upper(),
        "strata": args.strata or "none",
        "seed": int(args.seed),
        "method": "random" if args.tier.upper() == "L1" else "stratified",
        "n_min": int(args.n_min),
        "fraction": float(args.fraction),
        "source_n_obs": int(adata.n_obs),
        "selected_count": len(selected),
        "strata_counts": strata_counts,
        "selected_ids_hash": hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest(),
        "source_hash": _hash_file(source),
        "output_sha256": _hash_file(output),
    }
    manifest_path = Path(args.manifest)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
