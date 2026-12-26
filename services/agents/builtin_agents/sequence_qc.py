"""Deterministic local FASTA/FASTQ QC Agent adapter."""
from __future__ import annotations

import gzip
import hashlib
import os
import uuid
from pathlib import Path
from typing import Iterator

from services.agents.contracts import AgentManifest, AgentResult

AGENT = {
    "agent_id": "sequence_qc",
    "version": "0.1.0",
    "kind": "analysis",
    "description": "FASTA/FASTQ QC: sequence count, bases, GC, Ns and length stats",
    "engine_ref": "local:sequence-qc@0.1.0",
    "execution_adapter": "local",
    "input_schema": {"type": "object", "required": ["path"]},
    "output_schema": {
        "type": "object",
        "required": ["format", "sequences", "bases", "gc_fraction", "n_bases"],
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


def _open_text(path: Path):
    if path.name.endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return path.open("r", encoding="utf-8", errors="replace")


def _detect_format(path: Path) -> str:
    with _open_text(path) as handle:
        for line in handle:
            value = line.strip()
            if not value:
                continue
            if value.startswith(">"):
                return "fasta"
            if value.startswith("@"):
                return "fastq"
            break
    raise ValueError("unrecognized sequence format; expected FASTA or FASTQ")


def _iter_fasta(path: Path) -> Iterator[str]:
    header = None
    chunks: list[str] = []
    with _open_text(path) as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(">"):
                if header is not None:
                    sequence = "".join(chunks)
                    if not sequence:
                        raise ValueError("empty FASTA sequence")
                    yield sequence
                header = line[1:].strip()
                chunks = []
            else:
                if header is None:
                    raise ValueError("FASTA sequence data before header")
                chunks.append(line)
    if header is not None:
        sequence = "".join(chunks)
        if not sequence:
            raise ValueError("empty FASTA sequence")
        yield sequence


def _iter_fastq(path: Path) -> Iterator[str]:
    with _open_text(path) as handle:
        lines = iter(handle)
        while True:
            try:
                header = next(lines)
            except StopIteration:
                return
            header = header.rstrip("\r\n")
            if not header:
                continue
            if not header.startswith("@"):
                raise ValueError("FASTQ record must start with @")
            try:
                sequence = next(lines).strip()
                plus = next(lines).rstrip("\r\n")
                quality = next(lines).rstrip("\r\n")
            except StopIteration as exc:
                raise ValueError("truncated FASTQ record") from exc
            if not plus.startswith("+"):
                raise ValueError("FASTQ separator must start with +")
            if len(sequence) != len(quality):
                raise ValueError("FASTQ sequence and quality lengths differ")
            yield sequence


def _resolve_path(task: dict) -> Path:
    raw = str(task.get("path") or "").strip()
    if not raw:
        raise ValueError("path is required")
    root = Path(os.environ.get("SCIPAL_SEQUENCE_QC_ROOT") or os.getcwd()).resolve()
    target = Path(raw)
    if not target.is_absolute():
        target = root / target
    target = target.resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError("path must be inside SCIPAL_SEQUENCE_QC_ROOT") from exc
    if not target.is_file():
        raise ValueError("sequence file not found")
    return target


class SequenceQcAgent:
    def __init__(self) -> None:
        self.manifest = AgentManifest.from_dict(AGENT)

    def execute(self, task: dict) -> AgentResult:
        path = _resolve_path(task)
        fmt = _detect_format(path)
        iterator = _iter_fasta(path) if fmt == "fasta" else _iter_fastq(path)
        sequences = 0
        bases = 0
        gc = 0
        n_bases = 0
        min_length: int | None = None
        max_length = 0
        for sequence in iterator:
            value = sequence.upper()
            length = len(value)
            sequences += 1
            bases += length
            gc += value.count("G") + value.count("C")
            n_bases += value.count("N")
            min_length = length if min_length is None else min(min_length, length)
            max_length = max(max_length, length)
        if sequences == 0:
            raise ValueError("no sequences found")
        run_id = str(task.get("run_id") or f"run_{uuid.uuid4().hex[:12]}")
        actual = {
            "format": fmt,
            "sequences": sequences,
            "bases": bases,
            "gc_fraction": round(gc / bases, 6) if bases else 0.0,
            "n_bases": n_bases,
            "min_length": int(min_length or 0),
            "max_length": max_length,
            "mean_length": round(bases / sequences, 3),
        }
        return AgentResult.from_dict({
            "result_id": f"res_sequence_qc_{uuid.uuid4().hex[:12]}",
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
                    f"{fmt} input: {sequences} sequences, {bases} bases, "
                    f"GC {actual['gc_fraction']}"
                ),
            }],
        })
