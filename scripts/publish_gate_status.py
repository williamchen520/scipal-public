#!/usr/bin/env python3
"""Publish an already-verified local gate PASS to GitHub for display only."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.ci_attestation import _git, _request  # noqa: E402
from scripts.local_merge_gate import _report_digest  # noqa: E402

REPORT_SCHEMA = "scipal.local_merge_gate.v2"
STATUS_CONTEXT = "scipal/local-merge-gate"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _int_or(value: Any, default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def validate_gate_report(report: dict[str, Any], sha: str) -> list[str]:
    errors: list[str] = []
    if report.get("schema") != REPORT_SCHEMA:
        errors.append("report schema is not v2")
    if report.get("status") != "passed":
        errors.append("local gate did not pass")
    if str(report.get("head_sha") or "") != sha or str(report.get("commit") or "") != sha:
        errors.append("report does not belong to the target SHA")
    if int(report.get("tests_run") or 0) <= 0:
        errors.append("report has no tests_run")
    if int(report.get("failures") or 0) != 0 or int(report.get("errors") or 0) != 0:
        errors.append("report has failures or errors")
    if _int_or(report.get("runner_exit_code"), -1) != 0:
        errors.append("runner exit code is not 0")
    if _int_or(report.get("local_ci_exit_code"), -1) != 0:
        errors.append("local_ci exit code is not 0")
    if not str(report.get("python_version") or "").startswith("3.12."):
        errors.append("report Python version is not 3.12")
    script = str(report.get("gate_script_sha256") or "")
    gate_files = report.get("gate_files") or {}
    if not _HEX64.fullmatch(script):
        errors.append("gate_script_sha256 is missing or malformed")
    if script != str(gate_files.get("scripts/local_merge_gate.py") or ""):
        errors.append("gate_script_sha256 does not match gate_files")
    if str(report.get("report_sha256") or "") != _report_digest(report):
        errors.append("report_sha256 does not match report content")
    return errors


def build_comment_body(report: dict[str, Any], sha: str) -> str:
    return "\n".join([
        "## Local Merge Gate — PASS (display only)",
        "",
        f"- commit: `{sha}`",
        f"- gate script SHA256: `{report['gate_script_sha256']}`",
        f"- local gate status: `{report['status']}`",
        f"- tests: `{report['tests_run']}` "
        f"(failures `{report['failures']}`, errors `{report['errors']}`)",
        f"- report SHA256: `{report['report_sha256']}`",
        "",
        "> This GitHub comment is evidence/display only. "
        "The local deterministic gate credential remains the merge authority.",
    ]) + "\n"


def build_status_payload(report: dict[str, Any], sha: str) -> dict[str, Any]:
    script = str(report["gate_script_sha256"])
    description = (
        f"local gate PASS {sha[:12]} gate {script[:12]} "
        f"tests={report['tests_run']} (display only)"
    )
    return {
        "state": "success",
        "context": STATUS_CONTEXT,
        "description": description[:140],
    }


def _raise_for_status(status: int, data: Any, action: str) -> None:
    if status >= 400:
        raise RuntimeError(f"{action} HTTP {status}: {data}")


def publish_comment(
    *,
    repo: str,
    pr: int,
    sha: str,
    report: dict[str, Any],
    token: str,
    dry_run: bool = False,
    request: Callable[..., tuple[int, Any]] = _request,
) -> dict[str, Any]:
    errors = validate_gate_report(report, sha)
    if errors:
        raise ValueError("; ".join(errors))
    if pr <= 0:
        raise ValueError("--pr is required for a PR comment")
    body = build_comment_body(report, sha)
    path = f"/repos/{repo}/issues/{pr}/comments"
    if dry_run:
        return {"path": path, "body": body}
    status, data = request(token, path, method="POST", payload={"body": body})
    _raise_for_status(status, data, "PR comment")
    return {"path": path, "status": status, "response": data}


def publish_status(
    *,
    repo: str,
    sha: str,
    report: dict[str, Any],
    token: str,
    dry_run: bool = False,
    request: Callable[..., tuple[int, Any]] = _request,
) -> dict[str, Any]:
    errors = validate_gate_report(report, sha)
    if errors:
        raise ValueError("; ".join(errors))
    payload = build_status_payload(report, sha)
    path = f"/repos/{repo}/statuses/{sha}"
    if dry_run:
        return {"path": path, "payload": payload}
    status, data = request(token, path, method="POST", payload=payload)
    _raise_for_status(status, data, "commit status")
    return {"path": path, "status": status, "response": data}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="williamchen520/sci-pal")
    parser.add_argument("--sha", default="")
    parser.add_argument("--pr", type=int, default=0)
    parser.add_argument("--local-report", default=str(ROOT / "artifacts" / "local-merge-gate.json"))
    parser.add_argument("--comment", action="store_true", help="post a PR comment")
    parser.add_argument("--status", action="store_true", help="post a commit status")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if not args.comment and not args.status:
        parser.error("choose --comment and/or --status")
    sha = args.sha or _git("rev-parse", "HEAD")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("SCIPAL_GITHUB_TOKEN") or ""
    if not args.dry_run and not token:
        print("GITHUB_TOKEN or SCIPAL_GITHUB_TOKEN is required", file=sys.stderr)
        return 2
    report_path = Path(args.local_report)
    try:
        report = json.loads(report_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"GATE_STATUS_FAILED invalid local report: {exc}", file=sys.stderr)
        return 2
    errors = validate_gate_report(report, sha)
    if errors:
        for error in errors:
            print(f"GATE_STATUS_FAILED {error}", file=sys.stderr)
        return 2
    results: dict[str, Any] = {}
    try:
        if args.comment:
            results["comment"] = publish_comment(
                repo=args.repo,
                pr=args.pr,
                sha=sha,
                report=report,
                token=token,
                dry_run=args.dry_run,
            )
        if args.status:
            results["status"] = publish_status(
                repo=args.repo,
                sha=sha,
                report=report,
                token=token,
                dry_run=args.dry_run,
            )
    except (ValueError, RuntimeError) as exc:
        print(f"GATE_STATUS_FAILED {exc}", file=sys.stderr)
        return 1
    print(json.dumps({
        "ok": True,
        "sha": sha,
        "gate_script_sha256": report["gate_script_sha256"],
        "local_gate_status": report["status"],
        "display_only": True,
        "dry_run": args.dry_run,
        "results": results,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
