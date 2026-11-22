#!/usr/bin/env python3
"""Live PR check watcher.

Read-only: prints state changes, optionally posts a webhook. It never comments,
adds labels, or merges.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

from scripts.merge_when_green import summarize_checks
from scripts.pr_green_notifier import _request


def signature(head: str, summary: Any) -> tuple:
    return (
        head,
        bool(summary.green),
        tuple(sorted(summary.red)),
        tuple(sorted(summary.pending)),
        tuple(sorted(summary.latest.items())),
    )


def _webhook(url: str, payload: dict[str, Any]) -> None:
    if not url:
        return
    try:
        request = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=15):
            pass
    except Exception:
        pass


def watch(
    repo: str,
    pr_number: int,
    *,
    token: str,
    interval: int = 20,
    timeout: int = 3600,
    once: bool = False,
    until_final: bool = False,
    webhook: str = "",
) -> int:
    deadline = time.time() + max(1, timeout)
    last = None
    while time.time() < deadline:
        status, pr = _request(token, "GET", f"/repos/{repo}/pulls/{pr_number}")
        if status >= 400:
            print(json.dumps({"ok": False, "error": f"PR HTTP {status}"}, ensure_ascii=False), flush=True)
            return 1
        head = str(pr.get("head", {}).get("sha") or "")
        status, runs = _request(token, "GET", f"/repos/{repo}/commits/{head}/check-runs?per_page=100")
        if status >= 400:
            print(json.dumps({"ok": False, "error": f"checks HTTP {status}"}, ensure_ascii=False), flush=True)
            return 1
        summary = summarize_checks((runs or {}).get("check_runs") or [])
        state = "green" if summary.green else ("red" if summary.red else "pending")
        sig = signature(head, summary)
        if sig != last:
            event = {
                "at": datetime.now(timezone.utc).isoformat(),
                "pr": pr_number,
                "head": head,
                "state": state,
                "red": summary.red,
                "pending": summary.pending,
            }
            print(json.dumps(event, ensure_ascii=False), flush=True)
            _webhook(webhook, {"event": "pr_watch", **event})
            last = sig
        if once:
            return 0
        if summary.green or summary.red:
            if until_final:
                return 0 if summary.green else 2
            if once:
                return 0
        time.sleep(max(5, interval))
    print(json.dumps({"ok": False, "reason": "timeout", "pr": pr_number}, ensure_ascii=False), flush=True)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default="williamchen520/sci-pal")
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--interval", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--until-final", action="store_true")
    parser.add_argument("--webhook", default=os.environ.get("SCIPAL_PR_WATCH_WEBHOOK", ""))
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("SCIPAL_GITHUB_TOKEN") or ""
    if not token:
        print(json.dumps({"ok": False, "error": "GITHUB_TOKEN or SCIPAL_GITHUB_TOKEN is required"}, ensure_ascii=False))
        return 2
    return watch(
        args.repo,
        args.pr,
        token=token,
        interval=args.interval,
        timeout=args.timeout,
        once=args.once,
        until_final=args.until_final,
        webhook=args.webhook,
    )


if __name__ == "__main__":
    raise SystemExit(main())
