#!/usr/bin/env python3
"""Collect remote GitHub checks and local gate evidence into one state summary."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.merge_when_green import summarize_checks  # noqa: E402

API = "https://api.github.com"


def _git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, encoding="utf-8"
    ).strip()


def _request(
    token: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        f"{API}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            return response.status, json.loads(response.read() or b"null")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"null")


def _check_run(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("id"),
        "name": str(row.get("name") or ""),
        "status": str(row.get("status") or ""),
        "conclusion": str(row.get("conclusion") or ""),
        "started_at": str(row.get("started_at") or ""),
        "completed_at": str(row.get("completed_at") or ""),
        "html_url": str(row.get("html_url") or ""),
        "details_url": str(row.get("details_url") or ""),
        "check_suite_id": (row.get("check_suite") or {}).get("id"),
    }


def _workflow_run(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("id"),
        "name": str(row.get("name") or ""),
        "event": str(row.get("event") or ""),
        "status": str(row.get("status") or ""),
        "conclusion": str(row.get("conclusion") or ""),
        "run_number": row.get("run_number"),
        "html_url": str(row.get("html_url") or ""),
        "created_at": str(row.get("created_at") or ""),
        "updated_at": str(row.get("updated_at") or ""),
    }


def _check_suite(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("id"),
        "status": str(row.get("status") or ""),
        "conclusion": str(row.get("conclusion") or ""),
        "head_sha": str(row.get("head_sha") or ""),
        "app": str((row.get("app") or {}).get("slug") or ""),
    }


def build_attestation(
    repo: str,
    sha: str,
    *,
    tree: str,
    check_runs: list[dict[str, Any]],
    workflow_runs: list[dict[str, Any]],
    check_suites: list[dict[str, Any]],
    local_gate: dict[str, Any] | None = None,
    generated_at: str = "",
) -> dict[str, Any]:
    summary = summarize_checks(check_runs)
    payload: dict[str, Any] = {
        "schema": "scipal.ci_attestation.v1",
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repo": repo,
        "sha": sha,
        "tree": tree,
        "source": "github_api",
        "checks": summary.as_dict(),
        "check_runs": [_check_run(row) for row in check_runs],
        "check_suites": [_check_suite(row) for row in check_suites],
        "workflow_runs": [_workflow_run(row) for row in workflow_runs],
        "local_gate": {
            key: local_gate.get(key)
            for key in (
                "schema",
                "head_sha",
                "commit",
                "tree",
                "merge_base_sha",
                "status",
                "runner_exit_code",
                "local_ci_exit_code",
                "tests_run",
                "tests_skipped",
                "failures",
                "errors",
                "gate_script_sha256",
                "gate_config_sha256",
                "dependency_lock_sha256",
                "test_target_sha256",
                "report_sha256",
            )
        } if local_gate else None,
    }
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["attestation_sha256"] = digest
    return payload


def _local_gate(path: str, sha: str) -> dict[str, Any] | None:
    if not path:
        return None
    target = Path(path)
    if not target.is_file():
        return None
    data = json.loads(target.read_text(encoding="utf-8-sig"))
    if str(data.get("commit") or "") != sha:
        raise ValueError("local gate commit does not match target SHA")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="williamchen520/sci-pal")
    parser.add_argument("--sha", default="")
    parser.add_argument("--output", default=str(ROOT / "artifacts" / "ci-attestation.json"))
    parser.add_argument("--local-report", default=str(ROOT / "artifacts" / "local-merge-gate.json"))
    args = parser.parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("SCIPAL_GITHUB_TOKEN") or ""
    if not token:
        print("GITHUB_TOKEN or SCIPAL_GITHUB_TOKEN is required", file=sys.stderr)
        return 2
    sha = args.sha or _git("rev-parse", "HEAD")
    tree = _git("rev-parse", "HEAD^{tree}")
    status, check_data = _request(token, f"/repos/{args.repo}/commits/{sha}/check-runs?per_page=100")
    if status >= 400:
        print(f"check-runs HTTP {status}", file=sys.stderr)
        return 1
    status, workflow_data = _request(token, f"/repos/{args.repo}/actions/runs?head_sha={sha}&per_page=100")
    if status >= 400:
        print(f"workflow-runs HTTP {status}", file=sys.stderr)
        return 1
    status, suite_data = _request(token, f"/repos/{args.repo}/commits/{sha}/check-suites?per_page=100")
    if status >= 400:
        suite_data = {}
    local_gate = _local_gate(args.local_report, sha)
    attestation = build_attestation(
        args.repo,
        sha,
        tree=tree,
        check_runs=(check_data or {}).get("check_runs") or [],
        workflow_runs=(workflow_data or {}).get("workflow_runs") or [],
        check_suites=(suite_data or {}).get("check_suites") or [],
        local_gate=local_gate,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(attestation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": bool(attestation["checks"]["green"]),
        "output": str(output),
        "sha": sha,
        "attestation_sha256": attestation["attestation_sha256"],
        "checks_green": attestation["checks"]["green"],
        "local_gate_present": local_gate is not None,
    }, ensure_ascii=False))
    return 0 if attestation["checks"]["green"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
