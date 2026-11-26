#!/usr/bin/env python3
"""Read-only merge gate: require sdd-pipeline-falsify success on a PR head.

This is a fallback when GitHub branch protection is unavailable. It never
merges anything; it only returns PASS/FAIL for a human or bot to honor.
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.request


def check(repo: str, pr: int, required: str = "sdd-pipeline-falsify") -> tuple[bool, str]:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        return False, "GITHUB_TOKEN missing"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    base = f"https://api.github.com/repos/{repo}"
    request = urllib.request.Request(f"{base}/pulls/{pr}", headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        pull = json.loads(response.read())
    sha = pull["head"]["sha"]
    request = urllib.request.Request(f"{base}/commits/{sha}/check-runs", headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        runs = json.loads(response.read()).get("check_runs", [])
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
    args = parser.parse_args()
    ok, detail = check(args.repo, args.pr, args.required)
    print(("PASS " if ok else "FAIL ") + detail)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
