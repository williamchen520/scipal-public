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
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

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


def _request(token: str, method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(f"{API}{path}", data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            return response.status, json.loads(response.read() or b"null")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"null")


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
) -> int:
    deadline = time.time() + max(1, timeout)
    initial_sha = ""
    while time.time() < deadline:
        status, pr = _request(token, "GET", f"/repos/{repo}/pulls/{pr_number}")
        if status >= 400:
            print(json.dumps({"ok": False, "error": f"PR fetch HTTP {status}", "detail": pr}, ensure_ascii=False))
            return 1
        sha = str(pr.get("head", {}).get("sha") or "")
        if not initial_sha:
            initial_sha = sha
            if approved_sha and approved_sha != sha:
                print(json.dumps({"ok": False, "reason": "approved SHA mismatch", "approved": approved_sha, "head": sha}, ensure_ascii=False))
                return 2
            if "merge-approved" not in _labels(pr):
                print(json.dumps({"ok": False, "reason": "label merge-approved is required"}, ensure_ascii=False))
                return 2
        elif sha != initial_sha:
            print(json.dumps({"ok": False, "reason": "head SHA changed after approval", "old": initial_sha, "new": sha}, ensure_ascii=False))
            return 2

        status, runs = _request(token, "GET", f"/repos/{repo}/commits/{sha}/check-runs?per_page=100")
        if status >= 400:
            print(json.dumps({"ok": False, "error": f"check-runs HTTP {status}"}, ensure_ascii=False))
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
        print(json.dumps(state, ensure_ascii=False), flush=True)
        if summary.red:
            print(json.dumps({"ok": False, "reason": "red checks", "red": summary.red}, ensure_ascii=False))
            return 2
        if summary.green and pr.get("mergeable") is True and pr.get("mergeable_state") != "blocked":
            if not merge:
                print(json.dumps({"ok": True, "reason": "ready; --merge not set"}, ensure_ascii=False))
                return 0
            status, result = _request(
                token,
                "PUT",
                f"/repos/{repo}/pulls/{pr_number}/merge",
                {"merge_method": "squash", "sha": sha},
            )
            if status >= 400:
                print(json.dumps({"ok": False, "reason": "merge rejected", "status": status, "detail": result}, ensure_ascii=False))
                return 1
            print(json.dumps({"ok": True, "merged": result.get("merged"), "sha": result.get("sha")}, ensure_ascii=False))
            return 0
        time.sleep(max(5, interval))
    print(json.dumps({"ok": False, "reason": "timeout", "head": initial_sha}, ensure_ascii=False))
    return 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default="williamchen520/sci-pal")
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--approved-sha", default="")
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--merge", action="store_true", help="actually squash merge when green")
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("SCIPAL_GITHUB_TOKEN") or ""
    if not token:
        print(json.dumps({"ok": False, "error": "GITHUB_TOKEN or SCIPAL_GITHUB_TOKEN is required"}, ensure_ascii=False))
        return 2
    return wait_and_merge(
        args.repo,
        args.pr,
        token=token,
        approved_sha=args.approved_sha,
        timeout=args.timeout,
        interval=args.interval,
        merge=args.merge,
    )


if __name__ == "__main__":
    raise SystemExit(main())
