"""Deterministic local BED interval QC Agent adapter."""
from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path

from services.agents.contracts import AgentManifest, AgentResult

AGENT = {
    "agent_id": "bed_stats",
    "version": "0.1.0",
    "kind": "analysis",
    "description": "BED interval QC: interval count, covered bp, length stats, chromosomes",
    "engine_ref": "local:bed-stats@0.1.0",
    "execution_adapter": "local",
    "input_schema": {"type": "object", "required": ["path"]},
    "output_schema": {
        "type": "object",
        "required": ["format", "intervals", "total_bp", "chromosomes"],
    },
    "state_schema": {"type": "object"},
    "arbitration_policy": {
        "intake": "always", "subject_type": "run", "default_stance": "supports",
    },
    "permissions": {"data_class": "raw", "network": False, "cloud": False},
    "effect_class": "read_only",
    "idempotency_support": "keyed",
    "idempotency_key_required": True,
    "cancel_semantics": "supported",
    "compensation_supported": False,
}


def _manifest_hash(manifest: AgentManifest) -> str:
    raw = f"{manifest.agent_id}@{manifest.version}:{manifest.engine_ref}".encode()
    return hashlib.sha256(raw).hexdigest()


def _resolve_path(task: dict) -> Path:
    raw = str(task.get("path") or "").strip()
    if not raw:
        raise ValueError("path is required")
    root = Path(os.environ.get("SCIPAL_BED_STATS_ROOT") or os.getcwd()).resolve()
    target = Path(raw)
    if not target.is_absolute():
        target = root / target
    target = target.resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError("path must be inside SCIPAL_BED_STATS_ROOT") from exc
    if not target.is_file():
        raise ValueError("BED file not found")
    return target


def _read_bed(path: Path) -> dict:
    intervals = 0
    total_bp = 0
    min_length: int | None = None
    max_length = 0
    chromosomes: set[str] = set()
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for lineno, raw in enumerate(handle, start=1):
            line = raw.strip()
            if not line or line.startswith("#") or line.startswith("track") or line.startswith("browser"):
                continue
            fields = line.split("\t")
            if len(fields) < 3:
                raise ValueError(f"BED line {lineno} must have at least 3 tab-separated columns")
            chrom = fields[0].strip()
            if not chrom:
                raise ValueError(f"BED line {lineno} has empty chromosome")
            try:
                start = int(fields[1])
                end = int(fields[2])
            except ValueError as exc:
                raise ValueError(f"BED line {lineno} has non-integer coordinates") from exc
            if start < 0 or end < start:
                raise ValueError(f"BED line {lineno} has invalid interval {start}-{end}")
            length = end - start
            intervals += 1
            total_bp += length
            min_length = length if min_length is None else min(min_length, length)
            max_length = max(max_length, length)
            chromosomes.add(chrom)
    if intervals == 0:
        raise ValueError("no BED intervals found")
    return {
        "format": "bed",
        "intervals": intervals,
        "total_bp": total_bp,
        "min_length": int(min_length or 0),
        "max_length": max_length,
        "mean_length": round(total_bp / intervals, 3),
        "chromosomes": sorted(chromosomes),
    }


class BedStatsAgent:
    def __init__(self) -> None:
        self.manifest = AgentManifest.from_dict(AGENT)

    def execute(self, task: dict) -> AgentResult:
        path = _resolve_path(task)
        actual = _read_bed(path)
        run_id = str(task.get("run_id") or f"run_{uuid.uuid4().hex[:12]}")
        return AgentResult.from_dict({
            "result_id": f"res_bed_stats_{uuid.uuid4().hex[:12]}",
            "run_id": run_id,
            "agent_id": self.manifest.agent_id,
            "agent_version": self.manifest.version,
            "manifest_hash": _manifest_hash(self.manifest),
            "subject_ref": {"subject_type": "run", "subject_id": run_id},
            "status": "completed",
            "actual": actual,
            "metrics": actual,
            "evidence_refs": [{
                "source_kind": "computed",
                "document_id": run_id,
                "anchor": {"run_id": run_id, "source": path.name},
                "quote": (
                    f"BED input: {actual['intervals']} intervals, "
                    f"{actual['total_bp']} bp"
                ),
            }],
        })
