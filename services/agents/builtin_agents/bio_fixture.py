"""Deterministic non-reference Agent adapter backed by FixtureBioRunner."""
from __future__ import annotations

import hashlib
import uuid
from typing import Any

from services.agents.contracts import AgentManifest, AgentResult
from services.runtime.bio_runner import FixtureBioRunner, RunRequest

AGENT = {
    "agent_id": "bio_fixture",
    "version": "0.1.0",
    "kind": "analysis",
    "description": "Fixture BioRunner adapter; no compute or external execution",
    "engine_ref": "local:fixture-bio@1",
    "execution_adapter": "local",
    "input_schema": {"type": "object"},
    "output_schema": {
        "type": "object",
        "required": ["fixture", "runner_job_id", "run_status"],
    },
    "state_schema": {"type": "object"},
    "arbitration_policy": {
        "intake": "always", "subject_type": "run", "default_stance": "supports",
    },
    "permissions": {"data_class": "public", "network": False, "cloud": False},
    "effect_class": "read_only",
    "idempotency_support": "keyed",
    "idempotency_key_required": True,
    "cancel_semantics": "supported",
    "compensation_supported": False,
}


def _manifest_hash(manifest: AgentManifest) -> str:
    raw = f"{manifest.agent_id}@{manifest.version}:{manifest.engine_ref}".encode()
    return hashlib.sha256(raw).hexdigest()


class BioFixtureAgent:
    def __init__(self) -> None:
        self.manifest = AgentManifest.from_dict(AGENT)

    def execute(self, task: dict) -> AgentResult:
        run_id = str(task.get("run_id") or f"run_{uuid.uuid4().hex[:12]}")
        request = RunRequest(
            run_id=run_id,
            workspace_id=str(task.get("workspace_id") or "ws_default"),
            experiment_id=str(task.get("experiment_id") or "exp_bio_fixture"),
            tool_id=str(task.get("tool_id") or "bio.fixture"),
            tool_version=str(task.get("tool_version") or "0.1.0"),
            engine_ref=str(task.get("engine_ref") or self.manifest.engine_ref),
            image_digest=str(task.get("image_digest") or "fixture-image"),
            parameter_set_id=str(task.get("parameter_set_id") or "fixture"),
            parameter_version=str(task.get("parameter_version") or "1"),
            parameters=dict(task.get("parameters") or {}),
            data_class="public",
            idempotency_key=str(
                task.get("idempotency_key") or f"bio_fixture:{run_id}"
            ),
        )
        runner = FixtureBioRunner(auto_complete=True)
        receipt = runner.submit(request)
        run_result = runner.collect(receipt.runner_job_id)
        actual = {
            "fixture": True,
            "runner_job_id": receipt.runner_job_id,
            "run_status": run_result.status,
        }
        return AgentResult.from_dict({
            "result_id": f"res_bio_{uuid.uuid4().hex[:12]}",
            "run_id": run_id,
            "agent_id": self.manifest.agent_id,
            "agent_version": self.manifest.version,
            "manifest_hash": _manifest_hash(self.manifest),
            "subject_ref": {"subject_type": "run", "subject_id": run_id},
            "status": "completed",
            "actual": actual,
            "evidence_refs": [{
                "source_kind": "computed",
                "document_id": run_id,
                "anchor": {"run_id": run_id, "fixture": True},
                "quote": "FixtureBioRunner completed without compute",
            }],
        })
