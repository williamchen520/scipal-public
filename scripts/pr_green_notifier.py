#!/usr/bin/env python3
"""Proactively notify a PR when checks are green or blocked.

This is a notifier, not an approver:
  - never adds governance-approved or merge-approved
  - never merges
  - comments once per head SHA + state
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

from scripts.merge_when_green import OK_CONCLUSIONS, summarize_checks

API = "https://api.github.com"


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


def marker(sha: str, state: str) -> str:
    return f"<!-- scipal-green-notifier:{sha}:{state} -->"


def comment_body(sha: str, summary: Any, checks: list[dict[str, Any]]) -> str:
    state = "green" if summary.green else ("red" if summary.red else "pending")
    lines = [marker(sha, state), f"## {'✅ 全绿' if state == 'green' else '⛔ 阻塞' if state == 'red' else '⏳ 检查中'}", ""]
    lines.append(f"head SHA: `{sha}`")
    lines.append("")
    if summary.red:
        lines.append("失败 check：")
        lines.extend(f"- `{name}`" for name in summary.red)
    if summary.pending:
        lines.append("未完成 check：")
        lines.extend(f"- `{name}`" for name in summary.pending)
    if state == "green":
        lines.append("")
        lines.append("全部 check 已通过。请人工确认：`批准执行` / `批准合并`。")
        lines.append("本通知不添加审批 label，不自动 merge。")
    lines.append("")
    lines.append(f"_generated at {datetime.now(timezone.utc).isoformat()}_")
    return "\n".join(lines)


def _post_webhook(url: str, payload: dict[str, Any]) -> None:
    if not url:
        return
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15):
            pass
    except Exception:
        # Notifications must never break the PR.
        pass


def notify(
    repo: str,
    pr_number: int,
    *,
    token: str,
    sha: str = "",
    comment: bool = True,
    webhook: str = "",
) -> int:
    status, pr = _request(token, "GET", f"/repos/{repo}/pulls/{pr_number}")
    if status >= 400:
        print(json.dumps({"ok": False, "error": f"PR fetch HTTP {status}"}, ensure_ascii=False))
        return 1
    head = str(pr.get("head", {}).get("sha") or "")
    if sha and sha != head:
        print(json.dumps({"ok": False, "reason": "head SHA mismatch", "expected": sha, "head": head}, ensure_ascii=False))
        return 2
    status, runs = _request(token, "GET", f"/repos/{repo}/commits/{head}/check-runs?per_page=100")
    if status >= 400:
        print(json.dumps({"ok": False, "error": f"check-runs HTTP {status}"}, ensure_ascii=False))
        return 1
    checks = (runs or {}).get("check_runs") or []
    summary = summarize_checks(checks)
    state = "green" if summary.green else ("red" if summary.red else "pending")
    result = {
        "ok": True,
        "pr": pr_number,
        "head": head,
        "state": state,
        "green": summary.green,
        "red": summary.red,
        "pending": summary.pending,
    }
    print(json.dumps(result, ensure_ascii=False))
    if state == "pending":
        return 0
    body = comment_body(head, summary, checks)
    if comment:
        status, comments = _request(token, "GET", f"/repos/{repo}/issues/{pr_number}/comments?per_page=100")
        if status < 400:
            for item in comments or []:
                if marker(head, state) in str(item.get("body") or ""):
                    result["comment_skipped"] = "duplicate"
                    print(json.dumps(result, ensure_ascii=False))
                    break
            else:
                status, created = _request(
                    token,
                    "POST",
                    f"/repos/{repo}/issues/{pr_number}/comments",
                    {"body": body},
                )
                if status >= 400:
                    result["comment_error"] = status
                else:
                    result["comment_url"] = created.get("html_url")
                print(json.dumps(result, ensure_ascii=False))
    _post_webhook(
        webhook,
        {"event": "pr_green_notifier", "repo": repo, "pr": pr_number, "sha": head, "state": state, "red": summary.red},
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default="williamchen520/sci-pal")
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--sha", default="")
    parser.add_argument("--no-comment", action="store_true")
    parser.add_argument("--webhook", default=os.environ.get("SCIPAL_PR_NOTIFY_WEBHOOK", ""))
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("SCIPAL_GITHUB_TOKEN") or ""
    if not token:
        print(json.dumps({"ok": False, "error": "GITHUB_TOKEN or SCIPAL_GITHUB_TOKEN is required"}, ensure_ascii=False))
        return 2
    return notify(
        args.repo,
        args.pr,
        token=token,
        sha=args.sha,
        comment=not args.no_comment,
        webhook=args.webhook,
    )


if __name__ == "__main__":
    raise SystemExit(main())
