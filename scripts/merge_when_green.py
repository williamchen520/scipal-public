#!/usr/bin/env python3
"""Conditional merge waiter for SciPal.

A human approves a PR with:
  label: merge-approved
  comment: 批准合并；条件：head SHA <sha>，全绿

This waiter only merges when:
  - the label is present
  - the head SHA has not changed
  - every latest check run is completed success/neutral/skipped
  - the PR is mergeable

It never adds the label and never merges a red PR.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.github_api import (  # noqa: E402
    DEFAULT_BACKOFF,
    DEFAULT_RETRIES,
    DEFAULT_TIMEOUT,
    TRANSIENT_STATUS,
    request_json,
)

API = "https://api.github.com"
OK_CONCLUSIONS = {"success", "neutral", "skipped"}
BLOCK_CONCLUSIONS = {
    "failure",
    "cancelled",
    "timed_out",
    "action_required",
    "stale",
    "startup_failure",
}


@dataclass
class CheckSummary:
    green: bool
    pending: list[str]
    red: list[str]
    latest: dict[str, str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "green": self.green,
            "pending": self.pending,
            "red": self.red,
            "latest": self.latest,
        }


def latest_by_name(runs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for run in runs:
        name = str(run.get("name") or "")
        if not name:
            continue
        current = latest.get(name)
        if current is None:
            latest[name] = run
            continue
        # Prefer the run with the newest started_at; fall back to id.
        key = (str(run.get("started_at") or ""), int(run.get("id") or 0))
        old = (str(current.get("started_at") or ""), int(current.get("id") or 0))
        if key > old:
            latest[name] = run
    return latest


def summarize_checks(runs: list[dict[str, Any]]) -> CheckSummary:
    latest = latest_by_name(runs)
    pending: list[str] = []
    red: list[str] = []
    for name, run in sorted(latest.items()):
        if run.get("status") != "completed":
            pending.append(name)
            continue
        conclusion = str(run.get("conclusion") or "")
        if conclusion not in OK_CONCLUSIONS:
            red.append(name)
    return CheckSummary(
        green=bool(latest) and not pending and not red,
        pending=pending,
        red=red,
        latest={name: str(run.get("conclusion") or run.get("status") or "") for name, run in latest.items()},
    )


def _request(
    token: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
) -> tuple[int, Any]:
    return request_json(
        token,
        path,
        method=method,
        payload=payload,
        timeout=timeout,
        retries=retries,
        backoff=backoff,
    )


def _labels(pr: dict[str, Any]) -> set[str]:
    return {str(item.get("name") or "") for item in pr.get("labels") or []}


def wait_and_merge(
    repo: str,
    pr_number: int,
    *,
    token: str,
    approved_sha: str = "",
    timeout: int = 3600,
    interval: int = 30,
    merge: bool = False,
    http_timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
    text: bool = False,
) -> int:
    def emit(payload: dict[str, Any], line: str) -> None:
        print(line if text else json.dumps(payload, ensure_ascii=False), flush=True)

    deadline = time.time() + max(1, timeout)
    initial_sha = ""
    while time.time() < deadline:
        status, pr = _request(
            token,
            "GET",
            f"/repos/{repo}/pulls/{pr_number}",
            timeout=http_timeout,
            retries=retries,
            backoff=backoff,
        )
        if status >= 400 or status == 0 or not isinstance(pr, dict):
            emit(
                {"ok": False, "error": f"PR fetch HTTP {status}", "detail": pr},
                f"MERGE_FAILED reason=pr_fetch status={status}",
            )
            return 1
        sha = str(pr.get("head", {}).get("sha") or "")
        if not initial_sha:
            initial_sha = sha
            if approved_sha and approved_sha != sha:
                emit(
                    {"ok": False, "reason": "approved SHA mismatch", "approved": approved_sha, "head": sha},
                    f"MERGE_FAILED reason=sha_mismatch approved={approved_sha} head={sha}",
                )
                return 2
            if "merge-approved" not in _labels(pr):
                emit(
                    {"ok": False, "reason": "label merge-approved is required"},
                    f"MERGE_FAILED reason=label_required pr={pr_number}",
                )
                return 2
        elif sha != initial_sha:
            emit(
                {"ok": False, "reason": "head SHA changed after approval", "old": initial_sha, "new": sha},
                f"MERGE_FAILED reason=head_changed old={initial_sha} new={sha}",
            )
            return 2

        status, runs = _request(
            token,
            "GET",
            f"/repos/{repo}/commits/{sha}/check-runs?per_page=100",
            timeout=http_timeout,
            retries=retries,
            backoff=backoff,
        )
        if status >= 400 or status == 0 or not isinstance(runs, dict):
            emit(
                {"ok": False, "error": f"check-runs HTTP {status}"},
                f"MERGE_FAILED reason=check_runs status={status}",
            )
            return 1
        summary = summarize_checks((runs or {}).get("check_runs") or [])
        state = {
            "pr": pr_number,
            "head": sha,
            "mergeable": bool(pr.get("mergeable")),
            "mergeable_state": pr.get("mergeable_state"),
            "checks": summary.as_dict(),
            "at": datetime.now(timezone.utc).isoformat(),
        }
        emit(
            state,
            f"MERGE_WAIT pr={pr_number} head={sha} mergeable={bool(pr.get('mergeable'))} "
            f"pending={len(summary.pending)} red={len(summary.red)}",
        )
        if summary.red:
            emit(
                {"ok": False, "reason": "red checks", "red": summary.red},
                f"MERGE_FAILED reason=red_checks red={','.join(summary.red)}",
            )
            return 2
        if summary.green and pr.get("mergeable") is True and pr.get("mergeable_state") != "blocked":
            if not merge:
                emit(
                    {"ok": True, "reason": "ready; --merge not set"},
                    f"MERGE_READY pr={pr_number} head={sha}",
                )
                return 0
            merge_payload = {"merge_method": "squash", "sha": sha}
            last_status, last_result = 0, {}
            for merge_attempt in range(max(0, retries) + 1):
                status, result = _request(
                    token,
                    "PUT",
                    f"/repos/{repo}/pulls/{pr_number}/merge",
                    merge_payload,
                    timeout=http_timeout,
                    retries=0,
                    backoff=backoff,
                )
                if (
                    200 <= status < 300
                    and isinstance(result, dict)
                    and result.get("merged")
                ):
                    emit(
                        {"ok": True, "merged": True, "sha": result.get("sha")},
                        f"MERGE_DONE pr={pr_number} head={sha} merge_sha={result.get('sha') or ''}",
                    )
                    return 0
                last_status, last_result = status, result
                # A timeout or 405 may mean the merge actually landed. Read the
                # PR back before retrying so we never duplicate the merge.
                check_status, pr_now = _request(
                    token,
                    "GET",
                    f"/repos/{repo}/pulls/{pr_number}",
                    timeout=http_timeout,
                    retries=retries,
                    backoff=backoff,
                )
                if (
                    check_status < 400
                    and isinstance(pr_now, dict)
                    and pr_now.get("merged")
                ):
                    merge_sha = str(pr_now.get("merge_commit_sha") or result.get("sha") or sha)
                    emit(
                        {"ok": True, "merged": True, "sha": merge_sha, "recovered": True},
                        f"MERGE_DONE pr={pr_number} head={sha} merge_sha={merge_sha} recovered=True",
                    )
                    return 0
                if status in TRANSIENT_STATUS or status == 0:
                    if merge_attempt < retries:
                        if backoff > 0:
                            time.sleep(float(backoff) * (merge_attempt + 1))
                        continue

                emit(
                    {"ok": False, "reason": "merge rejected", "status": status, "detail": result},
                    f"MERGE_FAILED reason=merge_rejected status={status}",
                )
                return 1
            emit(
                {"ok": False, "reason": "merge request failed", "status": last_status, "detail": last_result},
                f"MERGE_FAILED reason=merge_request status={last_status}",
            )
            return 1
        time.sleep(max(5, interval))
    emit(
        {"ok": False, "reason": "timeout", "head": initial_sha},
        f"MERGE_FAILED reason=timeout head={initial_sha}",
    )
    return 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default="williamchen520/sci-pal")
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--approved-sha", default="")
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--merge", action="store_true", help="actually squash merge when green")
    parser.add_argument("--http-timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES)
    parser.add_argument("--backoff", type=float, default=DEFAULT_BACKOFF)
    parser.add_argument("--text", action="store_true", help="print plain-text lines instead of JSON")
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("SCIPAL_GITHUB_TOKEN") or ""
    if not token:
        print(
            "MERGE_FAILED reason=missing_token"
            if args.text
            else json.dumps({"ok": False, "error": "GITHUB_TOKEN or SCIPAL_GITHUB_TOKEN is required"}, ensure_ascii=False)
        )
        return 2
    return wait_and_merge(
        args.repo,
        args.pr,
        token=token,
        approved_sha=args.approved_sha,
        timeout=args.timeout,
        interval=args.interval,
        merge=args.merge,
        http_timeout=args.http_timeout,
        retries=args.retries,
        backoff=args.backoff,
        text=args.text,
    )


if __name__ == "__main__":
    raise SystemExit(main())
