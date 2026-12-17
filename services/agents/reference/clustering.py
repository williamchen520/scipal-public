"""Reference clustering Agent (C4).

Synthetic data is intentional: this is a deterministic vertical that proves the
AgentResult -> ArbitrationIntake -> FeedbackRouter loop without external data.
"""
from __future__ import annotations

import hashlib
import json
import uuid

import numpy as np
from sklearn.cluster import KMeans

from services.agents.contracts import AgentManifest, AgentResult
from services.arbitration.contracts import ArbitrationFeedback

AGENT = {
    "agent_id": "reference_clustering",
    "version": "0.1.0",
    "kind": "analysis",
    "description": "reference KMeans clustering with adjustable resolution",
    "engine_ref": "sklearn:kmeans@1.9",
    "execution_adapter": "local",
    "input_schema": {"type": "object"},
    "output_schema": {
        "type": "object",
        "required": ["clusters", "resolution"],
        "properties": {"clusters": {"type": "integer"}, "resolution": {"type": "number"}},
    },
    "state_schema": {"type": "object"},
    "arbitration_policy": {"intake": "always", "subject_type": "run", "default_stance": "supports"},
    "adjustable_parameters": [
        {
            "name": "clustering.resolution",
            "type": "number",
            "target_step": "clustering",
            "default": 0.8,
            "min": 0.2,
            "max": 2.0,
            "step": 0.1,
        }
    ],
    "permissions": {"data_class": "public", "network": False, "cloud": False},
    "effect_class": "read_only",
    "idempotency_support": "none",
    "idempotency_key_required": False,
    "cancel_semantics": "supported",
    "compensation_supported": False,
    "external_operation_id_field": "",
}


def _manifest_hash(manifest: AgentManifest) -> str:
    raw = f"{manifest.agent_id}@{manifest.version}:{manifest.engine_ref}".encode()
    return hashlib.sha256(raw).hexdigest()


def _points() -> np.ndarray:
    return np.array([[index * 0.1, (index % 4) * 0.5] for index in range(40)], dtype=float)


class ReferenceClusteringAgent:
    def __init__(self) -> None:
        self.manifest = AgentManifest.from_dict(AGENT)

    def execute(self, task: dict) -> AgentResult:
        run_id = str(task.get("run_id") or f"run_{uuid.uuid4().hex[:12]}")
        resolution = float(task.get("resolution", self.manifest.adjustable_parameters[0].default))
        n_clusters = max(2, min(6, int(round(resolution * 5))))
        model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        model.fit(_points())
        actual = {"clusters": int(n_clusters), "resolution": resolution, "inertia": float(model.inertia_)}
        return AgentResult.from_dict(
            {
                "result_id": f"res_{uuid.uuid4().hex[:12]}",
                "run_id": run_id,
                "agent_id": self.manifest.agent_id,
                "agent_version": self.manifest.version,
                "manifest_hash": _manifest_hash(self.manifest),
                "subject_ref": {"subject_type": "run", "subject_id": run_id},
                "status": "completed",
                "actual": actual,
                "evidence_refs": [
                    {
                        "source_kind": "computed",
                        "document_id": run_id,
                        "anchor": {"run_id": run_id, "metric": "clusters", "value": n_clusters},
                        "quote": json.dumps(actual, sort_keys=True),
                    }
                ],
            }
        )

    def apply(self, feedback: ArbitrationFeedback) -> AgentResult:
        if feedback.parameter != "clustering.resolution":
            raise ValueError(f"unsupported parameter: {feedback.parameter}")
        return self.execute({"resolution": feedback.suggested_value})
