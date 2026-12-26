"""Fixed PBMC3K Scanpy workflow Agent adapter with human-gate enforcement."""
from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path
from typing import Any

from services.agents.contracts import AgentManifest, AgentResult
from services.runtime.scanpy_runner import ScanpyLocalRunner
from services.runtime.scanpy_workflow import pbmc3k_contract

ROOT = Path(__file__).resolve().parents[3]
STEP_SCRIPT = ROOT / "scripts" / "scanpy_pbmc3k_step.py"

AGENT = {
    "agent_id": "scanpy_workflow",
    "version": "0.1.0",
    "kind": "analysis",
    "description": "Run the fixed PBMC3K Scanpy workflow; gates require approved_nodes",
    "engine_ref": "scanpy:pbmc3k-workflow@0.1.0",
    "execution_adapter": "local",
    "input_schema": {
        "type": "object",
        "required": ["data_path"],
    },
    "output_schema": {
        "type": "object",
        "required": ["status", "output_path", "step_ids"],
    },
    "state_schema": {"type": "object"},
    "arbitration_policy": {
        "intake": "always", "subject_type": "run", "default_stance": "supports",
    },
    "permissions": {"data_class": "mixed", "network": False, "cloud": False},
    "effect_class": "idempotent_write",
    "idempotency_support": "keyed",
    "idempotency_key_required": True,
    "cancel_semantics": "unsupported",
    "compensation_supported": False,
}


def _manifest_hash(manifest: AgentManifest) -> str:
    raw = f"{manifest.agent_id}@{manifest.version}:{manifest.engine_ref}".encode()
    return hashlib.sha256(raw).hexdigest()


class ScanpyWorkflowAgent:
    def __init__(self) -> None:
        self.manifest = AgentManifest.from_dict(AGENT)

    def execute(self, task: dict) -> AgentResult:
        data_path = str(task.get("data_path") or "").strip()
        if not data_path:
            raise ValueError("data_path is required")
        approved = task.get("approved_nodes") or []
        if isinstance(approved, str):
            approved = [approved]
        if not isinstance(approved, (list, tuple)):
            raise ValueError("approved_nodes must be a list")
        run_id = str(task.get("run_id") or f"run_{uuid.uuid4().hex[:12]}")
        work_root = Path(
            task.get("work_root")
            or (ROOT / "logs" / "agent_artifacts" / run_id)
        )
        runner = ScanpyLocalRunner(
            os.environ.get("SCIPAL_SCANPY_PYTHON", "python"),
            STEP_SCRIPT,
            work_root,
        )
        result = runner.run_contract(
            pbmc3k_contract(),
            data_path,
            approved_nodes=set(str(item) for item in approved),
            stop_at_gate=True,
        )
        if result.get("status") == "awaiting_approval":
            raise ValueError(
                f"awaiting human approval for node: {result.get('waiting_for')}"
            )
        if result.get("status") != "completed":
            raise RuntimeError(f"scanpy workflow ended with {result.get('status')}")
        steps = list(result.get("results") or [])
        artifact_refs: list[dict[str, Any]] = []
        for step in steps:
            artifact_refs.extend(step.get("artifact_refs") or [])
        metrics = dict(steps[-1].get("metrics") or {}) if steps else {}
        return AgentResult.from_dict({
            "result_id": f"res_scanpy_workflow_{uuid.uuid4().hex[:12]}",
            "run_id": run_id,
            "agent_id": self.manifest.agent_id,
            "agent_version": self.manifest.version,
            "manifest_hash": _manifest_hash(self.manifest),
            "subject_ref": {"subject_type": "run", "subject_id": run_id},
            "status": "completed",
            "actual": {
                "status": "completed",
                "output_path": str(result.get("output_path") or ""),
                "step_ids": [str(step.get("step_id") or "") for step in steps],
            },
            "metrics": metrics,
            "artifact_refs": artifact_refs,
        })
