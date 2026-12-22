"""Hardened sandbox launch profile for TS Agent code execution.

This module builds and validates a bounded container spec. It does not start a
container; the SciPal sandbox runner remains the execution owner.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

ALLOWED_IMAGES = frozenset({"scipal-app:latest", "python:3.12-slim"})
DEFAULT_IMAGE = "scipal-app:latest"
SANDBOX_USER = "65534:65534"
MAX_TIMEOUT_SECONDS = 120
DEFAULT_TIMEOUT_SECONDS = 60


class SandboxSpecError(ValueError):
    def __init__(self, message: str, code: str = "sandbox_spec_error") -> None:
        super().__init__(message)
        self.code = code


def build_sandbox_spec(
    *,
    workspace_path: str | Path,
    artifact_path: str | Path | None = None,
    image: str = DEFAULT_IMAGE,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    image = str(image or DEFAULT_IMAGE).strip()
    if image not in ALLOWED_IMAGES:
        raise SandboxSpecError(f"image not allowed: {image}", "image_not_allowed")
    try:
        timeout = int(timeout_seconds)
    except (TypeError, ValueError) as exc:
        raise SandboxSpecError("timeout_seconds must be an integer", "invalid_timeout") from exc
    if timeout < 1 or timeout > MAX_TIMEOUT_SECONDS:
        raise SandboxSpecError(
            f"timeout must be 1..{MAX_TIMEOUT_SECONDS}", "invalid_timeout",
        )
    workspace = str(Path(workspace_path).resolve())
    artifacts = str(Path(artifact_path).resolve()) if artifact_path else ""
    return {
        "image": image,
        "user": SANDBOX_USER,
        "network": "none",
        "read_only_root": True,
        "cap_drop": ["ALL"],
        "no_new_privileges": True,
        "network_isolation": True,
        "memory": "512m",
        "cpus": 0.5,
        "pids_limit": 128,
        "timeout_seconds": timeout,
        "tmpfs": "/tmp:rw,size=64m",
        "workspace_mount": {"source": workspace, "target": "/workspace", "mode": "ro"},
        "artifact_mount": (
            {"source": artifacts, "target": "/artifacts", "mode": "rw"}
            if artifacts else None
        ),
    }


def docker_run_args(spec: dict[str, Any], container_name: str = "") -> list[str]:
    if not isinstance(spec, dict):
        raise SandboxSpecError("sandbox spec must be an object")
    required = ("image", "user", "network", "memory", "cpus", "pids_limit")
    for field in required:
        if not spec.get(field):
            raise SandboxSpecError(f"sandbox spec missing {field}", "invalid_spec")
    if spec.get("network") != "none":
        raise SandboxSpecError("sandbox network must be none", "network_not_isolated")
    if not spec.get("read_only_root") or not spec.get("no_new_privileges"):
        raise SandboxSpecError("sandbox hardening flags are required", "missing_hardening")
    args = [
        "docker", "run", "--rm",
        "--network", "none",
        "--memory", str(spec["memory"]),
        "--cpus", str(spec["cpus"]),
        "--pids-limit", str(int(spec["pids_limit"])),
        "--read-only",
        "--tmpfs", str(spec.get("tmpfs") or "/tmp:rw,size=64m"),
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", str(spec["user"]),
    ]
    if container_name:
        args += ["--name", container_name]
    workspace = spec.get("workspace_mount") or {}
    if not workspace.get("source"):
        raise SandboxSpecError("workspace mount source is required", "workspace_required")
    args += [
        "-v", f"{workspace['source']}:{workspace.get('target', '/workspace')}:ro",
        "-w", str(workspace.get("target", "/workspace")),
    ]
    artifact = spec.get("artifact_mount") or {}
    if artifact.get("source"):
        args += [
            "-v", f"{artifact['source']}:{artifact.get('target', '/artifacts')}:rw",
        ]
    args.append(str(spec["image"]))
    return args
