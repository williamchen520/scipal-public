#!/usr/bin/env python3
"""Publish an already-verified local gate PASS to GitHub for display only."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.ci_attestation import _git  # noqa: E402
from scripts.github_api import (  # noqa: E402
    DEFAULT_BACKOFF,
    DEFAULT_RETRIES,
    DEFAULT_TIMEOUT,
    TRANSIENT_STATUS,
    request_json,
)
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


def comment_marker(sha: str, report_sha256: str) -> str:
    return f"<!-- scipal-local-gate:{sha}:{report_sha256} -->"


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
        comment_marker(sha, str(report["report_sha256"])),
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


def _find_comment(
    *,
    repo: str,
    pr: int,
    marker: str,
    token: str,
    request: Callable[..., tuple[int, Any]],
    timeout: float,
    retries: int,
    backoff: float,
    tolerate_errors: bool = False,
) -> dict[str, Any] | None:
    for page in range(1, 11):
        status, data = request(
            token,
            f"/repos/{repo}/issues/{pr}/comments?per_page=100&page={page}",
            method="GET",
            timeout=timeout,
            retries=retries,
            backoff=backoff,
        )
        if status == 0 or status >= 400:
            if tolerate_errors:
                return None
            raise RuntimeError(f"list PR comments HTTP {status}: {data}")
        items = data if isinstance(data, list) else []
        for item in items:
            if isinstance(item, dict) and marker in str(item.get("body") or ""):
                return item
        if len(items) < 100:
            return None
    return None


def _find_status(
    *,
    repo: str,
    sha: str,
    payload: dict[str, Any],
    token: str,
    request: Callable[..., tuple[int, Any]],
    timeout: float,
    retries: int,
    backoff: float,
    tolerate_errors: bool = False,
) -> dict[str, Any] | None:
    status, data = request(
        token,
        f"/repos/{repo}/commits/{sha}/statuses?per_page=100",
        method="GET",
        timeout=timeout,
        retries=retries,
        backoff=backoff,
    )
    if status == 0 or status >= 400:
        if tolerate_errors:
            return None
        raise RuntimeError(f"list commit statuses HTTP {status}: {data}")
    items = data if isinstance(data, list) else []
    for item in items:
        if not isinstance(item, dict):
            continue
        if (
            item.get("context") == payload.get("context")
            and item.get("state") == payload.get("state")
            and item.get("description") == payload.get("description")
        ):
            return item
    return None


def publish_comment(
    *,
    repo: str,
    pr: int,
    sha: str,
    report: dict[str, Any],
    token: str,
    dry_run: bool = False,
    request: Callable[..., tuple[int, Any]] = request_json,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
) -> dict[str, Any]:
    errors = validate_gate_report(report, sha)
    if errors:
        raise ValueError("; ".join(errors))
    if pr <= 0:
        raise ValueError("--pr is required for a PR comment")
    body = build_comment_body(report, sha)
    path = f"/repos/{repo}/issues/{pr}/comments"
    if dry_run:
        return {"path": path, "body": body, "dry_run": True}
    marker = comment_marker(sha, str(report["report_sha256"]))
    existing = _find_comment(
        repo=repo,
        pr=pr,
        marker=marker,
        token=token,
        request=request,
        timeout=timeout,
        retries=retries,
        backoff=backoff,
    )
    if existing is not None:
        return {
            "path": path,
            "status": 200,
            "skipped": True,
            "reason": "already published",
            "comment_id": existing.get("id"),
            "response": existing,
        }
    last_status, last_data = 0, {}
    for attempt in range(max(0, retries) + 1):
        status, data = request(
            token,
            path,
            method="POST",
            payload={"body": body},
            timeout=timeout,
            retries=0,
            backoff=backoff,
        )
        if 200 <= status < 300:
            return {"path": path, "status": status, "response": data}
        last_status, last_data = status, data
        if status == 0 or status in TRANSIENT_STATUS:
            # The POST may have landed even though the response was lost.
            existing = _find_comment(
                repo=repo,
                pr=pr,
                marker=marker,
                token=token,
                request=request,
                timeout=timeout,
                retries=retries,
                backoff=backoff,
                tolerate_errors=True,
            )
            if existing is not None:
                return {
                    "path": path,
                    "status": 200,
                    "skipped": True,
                    "reason": "recovered existing comment",
                    "comment_id": existing.get("id"),
                    "response": existing,
                }
            if attempt < retries:
                if backoff > 0:
                    time.sleep(float(backoff) * (attempt + 1))
                continue
        break
    raise RuntimeError(f"PR comment HTTP {last_status}: {last_data}")


def publish_status(
    *,
    repo: str,
    sha: str,
    report: dict[str, Any],
    token: str,
    dry_run: bool = False,
    request: Callable[..., tuple[int, Any]] = request_json,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
) -> dict[str, Any]:
    errors = validate_gate_report(report, sha)
    if errors:
        raise ValueError("; ".join(errors))
    payload = build_status_payload(report, sha)
    path = f"/repos/{repo}/statuses/{sha}"
    if dry_run:
        return {"path": path, "payload": payload, "dry_run": True}
    existing = _find_status(
        repo=repo,
        sha=sha,
        payload=payload,
        token=token,
        request=request,
        timeout=timeout,
        retries=retries,
        backoff=backoff,
    )
    if existing is not None:
        return {
            "path": path,
            "status": 200,
            "skipped": True,
            "reason": "already published",
            "response": existing,
        }
    last_status, last_data = 0, {}
    for attempt in range(max(0, retries) + 1):
        status, data = request(
            token,
            path,
            method="POST",
            payload=payload,
            timeout=timeout,
            retries=0,
            backoff=backoff,
        )
        if 200 <= status < 300:
            return {"path": path, "status": status, "response": data}
        last_status, last_data = status, data
        if status == 0 or status in TRANSIENT_STATUS:
            existing = _find_status(
                repo=repo,
                sha=sha,
                payload=payload,
                token=token,
                request=request,
                timeout=timeout,
                retries=retries,
                backoff=backoff,
                tolerate_errors=True,
            )
            if existing is not None:
                return {
                    "path": path,
                    "status": 200,
                    "skipped": True,
                    "reason": "recovered existing status",
                    "response": existing,
                }
            if attempt < retries:
                if backoff > 0:
                    time.sleep(float(backoff) * (attempt + 1))
                continue
        break
    raise RuntimeError(f"commit status HTTP {last_status}: {last_data}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="williamchen520/sci-pal")
    parser.add_argument("--sha", default="")
    parser.add_argument("--pr", type=int, default=0)
    parser.add_argument("--local-report", default=str(ROOT / "artifacts" / "local-merge-gate.json"))
    parser.add_argument("--comment", action="store_true", help="post a PR comment")
    parser.add_argument("--status", action="store_true", help="post a commit status")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES)
    parser.add_argument("--backoff", type=float, default=DEFAULT_BACKOFF)
    parser.add_argument("--text", action="store_true", help="print a plain-text summary line")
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
                timeout=args.timeout,
                retries=args.retries,
                backoff=args.backoff,
            )
        if args.status:
            results["status"] = publish_status(
                repo=args.repo,
                sha=sha,
                report=report,
                token=token,
                dry_run=args.dry_run,
                timeout=args.timeout,
                retries=args.retries,
                backoff=args.backoff,
            )
    except (ValueError, RuntimeError) as exc:
        print(f"GATE_STATUS_FAILED {exc}", file=sys.stderr)
        return 1
    result = {
        "ok": True,
        "sha": sha,
        "gate_script_sha256": report["gate_script_sha256"],
        "local_gate_status": report["status"],
        "display_only": True,
        "dry_run": args.dry_run,
        "results": results,
    }
    if args.text:
        parts = [f"GATE_STATUS_OK sha={sha}"]
        if args.comment:
            item = results.get("comment", {})
            state = "skipped" if item.get("skipped") else ("dry_run" if args.dry_run else "posted")
            parts.append(f"comment={state}")
        if args.status:
            item = results.get("status", {})
            state = "skipped" if item.get("skipped") else ("dry_run" if args.dry_run else "posted")
            parts.append(f"status={state}")
        print(" ".join(parts))
    else:
        print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
