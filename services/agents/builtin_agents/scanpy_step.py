"""Fixed-step Scanpy Agent adapter.

This adapter never accepts an arbitrary command or script path. It delegates
to the existing audited ScanpyLocalRunner step contract and requires an
explicit SCIPAL_SCANPY_PYTHON environment when a separate scanpy env is used.
"""
from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path
from typing import Any

from services.agents.contracts import AgentManifest, AgentResult
from services.runtime.scanpy_runner import ScanpyLocalRunner

ROOT = Path(__file__).resolve().parents[3]
STEP_SCRIPT = ROOT / "scripts" / "scanpy_pbmc3k_step.py"

AGENT = {
    "agent_id": "scanpy_step",
    "version": "0.1.0",
    "kind": "analysis",
    "description": "Run one fixed Scanpy PBMC3K step with an audited checkpoint",
    "engine_ref": "scanpy:fixed-step@0.1.0",
    "execution_adapter": "local",
    "input_schema": {
        "type": "object",
        "required": ["step_id"],
    },
    "output_schema": {
        "type": "object",
        "required": ["step_id", "metrics", "artifact_refs"],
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


class ScanpyStepAgent:
    def __init__(self) -> None:
        self.manifest = AgentManifest.from_dict(AGENT)

    def execute(self, task: dict) -> AgentResult:
        step_id = str(task.get("step_id") or task.get("node_id") or "").strip()
        if not step_id:
            raise ValueError("step_id is required")
        data_path = str(task.get("data_path") or "").strip()
        input_path = str(task.get("input_path") or data_path).strip()
        if not input_path:
            raise ValueError("input_path or data_path is required")
        run_id = str(task.get("run_id") or f"run_{uuid.uuid4().hex[:12]}")
        work_root = Path(
            task.get("work_root")
            or (ROOT / "logs" / "agent_artifacts" / run_id)
        )
        python_executable = os.environ.get("SCIPAL_SCANPY_PYTHON", "python")
        runner = ScanpyLocalRunner(python_executable, STEP_SCRIPT, work_root)
        result = runner.execute_step(
            step_id,
            input_path,
            params=dict(task.get("params") or {}),
            data_path=data_path,
            node_id=str(task.get("node_id") or step_id),
        )
        return AgentResult.from_dict({
            "result_id": f"res_scanpy_{uuid.uuid4().hex[:12]}",
            "run_id": run_id,
            "agent_id": self.manifest.agent_id,
            "agent_version": self.manifest.version,
            "manifest_hash": _manifest_hash(self.manifest),
            "subject_ref": {"subject_type": "run", "subject_id": run_id},
            "status": "completed",
            "actual": {
                "step_id": step_id,
                "output_path": str(result.get("output_path") or ""),
                "metrics_path": str(result.get("metrics_path") or ""),
            },
            "metrics": dict(result.get("metrics") or {}),
            "artifact_refs": list(result.get("artifact_refs") or []),
        })
