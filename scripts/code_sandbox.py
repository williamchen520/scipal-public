#!/usr/bin/env python3
"""Run an approved implementation proposal in a disposable Docker sandbox.

The sandbox has no network, a read-only workspace, resource limits and a
non-root user. It is a local trusted-user tool, not a public execution API.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in os.sys.path:
    os.sys.path.insert(0, str(ROOT))

from code_rag.implement import validate_files


def proposal_sha256(files: list[dict]) -> str:
    canonical = json.dumps(
        sorted(({"path": str(item.get("path") or ""), "content": str(item.get("content") or "")} for item in files),
               key=lambda item: item["path"]),
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def artifacts_sha256(artifacts: list[dict]) -> str:
    canonical = json.dumps(
        sorted(({"path": str(item.get("path") or ""), "sha256": str(item.get("sha256") or "")} for item in artifacts),
               key=lambda item: item["path"]),
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def image_id(image: str) -> str:
    try:
        result = subprocess.run(
            ["docker", "image", "inspect", "--format", "{{.Id}}", image],
            capture_output=True, text=True, timeout=10, check=False,
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except Exception:  # noqa: BLE001
        return ""


def docker_command(
    workdir: Path,
    image: str,
    test_module: str,
    timeout: int,
    artifact_dir: Path | None = None,
) -> tuple[list[str], str]:
    name = f"scipal-sandbox-{uuid.uuid4().hex[:10]}"
    command = [
        "docker", "run", "--rm",
        "--name", name,
        "--network", "none",
        "--memory", "512m",
        "--cpus", "0.5",
        "--pids-limit", "128",
        "--read-only",
        "--tmpfs", "/tmp:rw,size=64m",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", "65534:65534",
        "--entrypoint", "python",
        "-e", "PYTHONDONTWRITEBYTECODE=1",
        "-e", f"SCIPAL_SANDBOX_TIMEOUT={timeout}",
        "-v", f"{workdir.resolve()}:/workspace:ro",
        "-w", "/workspace",
    ]
    if artifact_dir is not None:
        command.extend([
            "-v", f"{artifact_dir.resolve()}:/artifacts:rw",
            "-e", "SCIPAL_ARTIFACT_DIR=/artifacts",
        ])
    command.extend([
        image,
        "-m", "unittest", "-v", test_module,
    ])
    return command, name


def _collect_artifacts(artifact_dir: Path, *, max_files: int = 50, max_bytes: int = 5_000_000) -> list[dict]:
    artifacts: list[dict] = []
    total = 0
    for path in sorted(artifact_dir.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        size = path.stat().st_size
        if size > max_bytes - total or len(artifacts) >= max_files:
            continue
        data = path.read_bytes()
        artifacts.append(
            {
                "path": str(path.relative_to(artifact_dir)).replace("\\", "/"),
                "size": size,
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
        total += size
    return artifacts


def run_sandbox(
    proposal: Path,
    *,
    image: str,
    test_module: str,
    timeout: int,
    artifact_dir: Path | None = None,
) -> dict:
    data = json.loads(proposal.read_text(encoding="utf-8-sig"))
    files = data.get("files") or []
    proposal_digest = proposal_sha256(files)
    errors = validate_files(files)
    if errors:
        return {"status": "rejected", "errors": errors}
    workdir = Path(tempfile.mkdtemp(prefix="scipal-sandbox-"))
    own_artifact_dir = artifact_dir is None
    artifact_dir = artifact_dir or Path(tempfile.mkdtemp(prefix="scipal-artifacts-"))
    artifact_dir.mkdir(parents=True, exist_ok=True)
    try:
        artifact_dir.chmod(0o777)
        for item in files:
            target = workdir / item["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(item["content"], encoding="utf-8")
        for path in [workdir, *workdir.rglob("*")]:
            try:
                path.chmod(0o755 if path.is_dir() else 0o644)
            except OSError:
                pass
        command, name = docker_command(workdir, image, test_module, timeout, artifact_dir)
        started = time.perf_counter()
        try:
            process = subprocess.run(
                command, capture_output=True, text=True, timeout=timeout, check=False
            )
            elapsed = round(time.perf_counter() - started, 2)
            artifacts = _collect_artifacts(artifact_dir)
            return {
                "status": "passed" if process.returncode == 0 else "failed",
                "exit_code": process.returncode,
                "duration_seconds": elapsed,
                "stdout": process.stdout[-8000:],
                "stderr": process.stderr[-8000:],
                "test_module": test_module,
                "image": image,
                "network": "none",
                "workspace": "read-only",
                "artifacts": artifacts,
                "artifact_dir": str(artifact_dir) if not own_artifact_dir else "",
                "provenance": {
                    "proposal_sha256": proposal_digest,
                    "image": image,
                    "image_id": image_id(image),
                    "artifacts_sha256": artifacts_sha256(artifacts),
                },
            }
        except subprocess.TimeoutExpired as exc:
            subprocess.run(["docker", "kill", name], capture_output=True, check=False)
            return {
                "status": "timeout",
                "exit_code": None,
                "duration_seconds": timeout,
                "stdout": (exc.stdout or "")[-4000:] if isinstance(exc.stdout, str) else "",
                "stderr": (exc.stderr or "")[-4000:] if isinstance(exc.stderr, str) else "",
                "test_module": test_module,
                "image": image,
                "artifacts": _collect_artifacts(artifact_dir),
            }
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        if own_artifact_dir:
            shutil.rmtree(artifact_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--proposal", required=True)
    parser.add_argument("--image", default="scipal-app:latest")
    parser.add_argument("--test-module", default="test_proposal")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = run_sandbox(
        Path(args.proposal), image=args.image, test_module=args.test_module, timeout=args.timeout
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"status={result['status']} exit={result.get('exit_code')} duration={result.get('duration_seconds')}")
        print(result.get("stdout", ""))
        if result.get("stderr"):
            print(result["stderr"])
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
