"""S9 Phase 3: controlled code_rag task adapter.

Reuses scripts/code_sandbox.py so Docker flags are not duplicated:
network none, read-only workspace, cap-drop, non-root, memory/pids/timeouts.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

from scripts.code_sandbox import run_sandbox

DEFAULT_IMAGE = "scipal-app:latest"
ALLOWED_IMAGES = {"scipal-app:latest", "python:3.12-slim"}
MAX_FILES = 20
MAX_TIMEOUT = 120


def validate_code_input(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], str, str, int]:
    files = payload.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("files must be a non-empty list")
    if len(files) > MAX_FILES:
        raise ValueError(f"too many files: {len(files)} > {MAX_FILES}")
    image = str(payload.get("image") or DEFAULT_IMAGE).strip()
    if image not in ALLOWED_IMAGES:
        raise ValueError(f"image not allowed: {image}")
    test_module = str(payload.get("test_module") or "test_proposal").strip()
    if not test_module.replace("_", "").replace(".", "").isalnum():
        raise ValueError("invalid test_module")
    timeout = int(payload.get("timeout") or 60)
    if timeout < 1 or timeout > MAX_TIMEOUT:
        raise ValueError(f"timeout must be 1..{MAX_TIMEOUT}")
    return files, image, test_module, timeout


def run_code_rag(payload: dict[str, Any], artifact_dir: Path | None = None) -> dict[str, Any]:
    files, image, test_module, timeout = validate_code_input(payload)
    with tempfile.TemporaryDirectory(prefix="scipal-code-task-") as tmp:
        proposal = Path(tmp) / "proposal.json"
        proposal.write_text(json.dumps({"files": files}, ensure_ascii=False), encoding="utf-8")
        result = run_sandbox(
            proposal,
            image=image,
            test_module=test_module,
            timeout=timeout,
            artifact_dir=artifact_dir,
        )
    provenance = dict(result.get("provenance") or {})
    source = {
        "library_id": str(payload.get("library_id") or ""),
        "snapshot_id": str(payload.get("snapshot_id") or ""),
        "commit": str(payload.get("commit") or ""),
    }
    environment = {
        "image": image,
        "image_id": provenance.get("image_id") or "",
        "network": "none",
        "workspace": "read-only",
        "test_module": test_module,
    }
    environment_hash = hashlib.sha256(
        json.dumps(environment, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    provenance.update({
        "source": source,
        "environment": environment,
        "environment_hash": environment_hash,
    })
    return {
        "kind": "code_rag",
        "sandbox": result,
        "provenance": provenance,
        "limits": {
            "network": "none",
            "workspace": "read-only",
            "image": image,
            "timeout_seconds": timeout,
        },
    }
