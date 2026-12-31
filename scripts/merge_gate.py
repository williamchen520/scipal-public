#!/usr/bin/env python3
"""Read-only merge gate: require sdd-pipeline-falsify success on a PR head.

This is a fallback when GitHub branch protection is unavailable. It never
merges anything; it only returns PASS/FAIL for a human or bot to honor.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.github_api import (  # noqa: E402
    DEFAULT_BACKOFF,
    DEFAULT_RETRIES,
    DEFAULT_TIMEOUT,
    request_json,
)


def check(
    repo: str,
    pr: int,
    required: str = "sdd-pipeline-falsify",
    *,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
) -> tuple[bool, str]:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        return False, "GITHUB_TOKEN missing"
    status, pull = request_json(
        token,
        f"/repos/{repo}/pulls/{pr}",
        timeout=timeout,
        retries=retries,
        backoff=backoff,
    )
    if status == 0 or status >= 400 or not isinstance(pull, dict):
        return False, f"pull fetch HTTP {status}: {pull}"
    sha = pull["head"]["sha"]
    status, data = request_json(
        token,
        f"/repos/{repo}/commits/{sha}/check-runs",
        timeout=timeout,
        retries=retries,
        backoff=backoff,
    )
    if status == 0 or status >= 400 or not isinstance(data, dict):
        return False, f"check-runs HTTP {status}: {data}"
    runs = data.get("check_runs", [])
    matches = [run for run in runs if run.get("name") == required]
    if not matches:
        return False, f"{required}: missing"
    conclusions = [run.get("conclusion") for run in matches]
    if all(item == "success" for item in conclusions):
        return True, f"{required}: success"
    return False, f"{required}: {conclusions}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--required", default="sdd-pipeline-falsify")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES)
    parser.add_argument("--backoff", type=float, default=DEFAULT_BACKOFF)
    args = parser.parse_args()
    ok, detail = check(
        args.repo,
        args.pr,
        args.required,
        timeout=args.timeout,
        retries=args.retries,
        backoff=args.backoff,
    )
    print(("PASS " if ok else "FAIL ") + detail)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
