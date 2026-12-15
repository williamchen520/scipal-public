"""S3.0: local Scanpy step runner with file checkpoints and gate policy."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from services.runtime.bio_workflow import validate_contract


class ScanpyRunnerError(RuntimeError):
    def __init__(self, message: str, code: str = "scanpy_runner_error") -> None:
        super().__init__(message)
        self.code = code


def _sha256(path: Path) -> str:
    if not path.exists():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return "sha256:" + digest.hexdigest()


class ScanpyLocalRunner:
    """Run one fixed Scanpy step at a time; never accepts arbitrary commands."""

    def __init__(self, python_executable: str | Path, step_script: str | Path, work_root: str | Path) -> None:
        self.python = Path(python_executable).expanduser()
        self.step_script = Path(step_script).expanduser()
        self.work_root = Path(work_root).expanduser()

    def execute_step(self, step_id: str, input_path: str | Path, params: dict[str, Any] | None = None,
                     data_path: str | Path = "", node_id: str = "") -> dict[str, Any]:
        step_dir = self.work_root / step_id
        step_dir.mkdir(parents=True, exist_ok=True)
        output = step_dir / f"{step_id}.h5ad"
        metrics_path = step_dir / f"{step_id}.metrics.json"
        command = [
            str(self.python), str(self.step_script), "--step", node_id or step_id,
            "--input", str(input_path), "--output", str(output), "--metrics", str(metrics_path),
            "--params", json.dumps(params or {}, ensure_ascii=False),
        ]
        if data_path:
            command += ["--data-path", str(data_path)]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            raise ScanpyRunnerError((result.stderr or result.stdout or "scanpy step failed")[-2000:], "scanpy_step_failed")
        if not output.exists() or not metrics_path.exists():
            raise ScanpyRunnerError("scanpy step did not produce checkpoint/metrics", "scanpy_output_missing")
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        return {
            "step_id": step_id,
            "output_path": str(output),
            "metrics_path": str(metrics_path),
            "output_sha256": _sha256(output),
            "metrics": metrics,
            "artifact_refs": [{
                "artifact_id": step_id,
                "sha256": _sha256(output),
                "media_type": "application/x-h5ad",
                "role": "output",
            }],
        }

    def run_contract(self, contract: dict[str, Any], data_path: str | Path, *, approved_nodes: set[str] | None = None,
                     stop_at_gate: bool = True) -> dict[str, Any]:
        value = validate_contract(contract)
        approved = approved_nodes or set()
        current = Path(data_path)
        results: list[dict[str, Any]] = []
        for node in value["nodes"]:
            node_id = str(node["node_id"])
            gate = str(node.get("gate_policy") or "none")
            if gate == "approve_before" and node_id not in approved:
                return {"status": "awaiting_approval", "waiting_for": node_id, "results": results}
            result = self.execute_step(node_id, current, node.get("params") or {}, data_path)
            results.append(result)
            current = Path(result["output_path"])
            if stop_at_gate and gate == "review_after" and node_id not in approved:
                return {"status": "awaiting_approval", "waiting_for": node_id, "results": results}
        return {"status": "completed", "output_path": str(current), "results": results}


class ScanpyRunCoordinator:
    """Advance a DB-backed run one step at a time and stop at human gates."""

    def __init__(self, runner: ScanpyLocalRunner, registry: Any | None = None) -> None:
        if registry is None:
            from services.runtime.bio_steps import BioStepRegistry
            registry = BioStepRegistry()
        self.runner = runner
        self.registry = registry

    def _checkpoint_path(self, workspace_id: str, run_id: str, step: dict[str, Any]) -> Path:
        outputs = step.get("outputs") or {}
        if isinstance(outputs, dict) and outputs.get("checkpoint_path"):
            return Path(str(outputs["checkpoint_path"]))
        for checkpoint in self.registry.list_checkpoints(workspace_id, run_id):
            if str(checkpoint.get("step_id") or "") == str(step.get("step_id") or ""):
                path = str(checkpoint.get("storage_path") or "")
                if path:
                    return Path(path)
        raise ScanpyRunnerError("step checkpoint path is missing", "scanpy_checkpoint_missing")

    def advance(self, workspace_id: str, run_id: str, contract: dict[str, Any], data_path: str | Path, *,
                storage_site_id: str = "") -> dict[str, Any]:
        value = validate_contract(contract)
        nodes = {str(node["node_id"]): node for node in value["nodes"]}
        steps = self.registry.initialize_steps(workspace_id, run_id, value)
        current = Path(data_path)
        results: list[dict[str, Any]] = []
        for step in steps:
            status = str(step.get("status") or "pending")
            if status == "completed":
                current = self._checkpoint_path(workspace_id, run_id, step)
                continue
            if status == "failed":
                return {"status": "failed", "waiting_for": "", "results": results, "step_id": step.get("step_id")}
            if status == "running":
                raise ScanpyRunnerError("step is already running; refuse concurrent execution", "scanpy_step_running")
            gate = str(step.get("gate_policy") or "none")
            if gate == "approve_before" and step.get("gate_status") != "approved":
                return {"status": "awaiting_approval", "waiting_for": str(step.get("step_id") or ""), "results": results}
            if status == "pending":
                self.registry.start_step(workspace_id, run_id, str(step["step_id"]))
            node = nodes.get(str(step.get("node_id") or ""), {})
            result = self.runner.execute_step(
                str(step.get("step_id") or ""), current, node.get("params") or {}, data_path,
                node_id=str(step.get("node_id") or ""),
            )
            self.registry.record_checkpoint(workspace_id, run_id, str(step["step_id"]), {
                "storage_site_id": storage_site_id,
                "storage_path": result["output_path"],
                "state_digest": result["output_sha256"],
                "artifact_refs": result["artifact_refs"],
                "outputs": {"checkpoint_path": result["output_path"], "sha256": result["output_sha256"]},
                "metrics": result["metrics"],
            })
            results.append({"step_id": step["step_id"], "result": result})
            current = Path(result["output_path"])
            if gate == "review_after":
                return {"status": "awaiting_approval", "waiting_for": str(step["step_id"]), "results": results}
        return {"status": "completed", "waiting_for": "", "output_path": str(current), "results": results}
