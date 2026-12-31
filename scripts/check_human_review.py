#!/usr/bin/env python3
"""Require a current human approval review for protected path changes.

This script is intended to run from the base-branch checkout in CI. It uses
GitHub's review identity rather than commit-message markers.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent.parent
PROTECTED_PATHS = {
    "ARCHITECTURE.json",
    "deploy/migrations.lock.json",
    "tests/test_suites.json",
    "tests/test_layers.json",
}
PROTECTED_PREFIXES = (
    ".github/workflows/",
    "scripts/",
)
TRUSTED_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR"}


def changed_paths(base: str, head: str) -> list[str]:
    output = subprocess.check_output(
        ["git", "diff", "--name-only", f"{base}...{head}"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
    )
    return [line.strip() for line in output.splitlines() if line.strip()]


def protected_changes(paths: list[str]) -> list[str]:
    return sorted(
        path for path in paths
        if path in PROTECTED_PATHS
        or any(path.startswith(prefix) for prefix in PROTECTED_PREFIXES)
    )


def latest_reviews(reviews: list[dict]) -> list[dict]:
    latest: dict[str, dict] = {}
    for review in sorted(reviews, key=lambda item: str(item.get("submitted_at") or "")):
        user = review.get("user") or {}
        login = str(user.get("login") or "").lower()
        if login:
            latest[login] = review
    return list(latest.values())


def approved_by_human(
    reviews: list[dict], *, head: str, author: str
) -> list[str]:
    approved: list[str] = []
    for review in latest_reviews(reviews):
        if review.get("state") != "APPROVED":
            continue
        user = review.get("user") or {}
        login = str(user.get("login") or "")
        if not login or login.lower() == author.lower():
            continue
        if user.get("type") != "User":
            continue
        if str(review.get("author_association") or "") not in TRUSTED_ASSOCIATIONS:
            continue
        if str(review.get("commit_id") or "") != head:
            continue
        approved.append(login)
    return sorted(set(approved))


def fetch_reviews(
    *, api_url: str, repo: str, pr: int, token: str
) -> list[dict]:
    reviews: list[dict] = []
    page = 1
    while True:
        query = urlencode({"per_page": 100, "page": page})
        url = f"{api_url.rstrip('/')}/repos/{repo}/pulls/{pr}/reviews?{query}"
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "SciPal-human-review-gate",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            batch = json.loads(response.read().decode("utf-8"))
        if not isinstance(batch, list):
            raise RuntimeError("GitHub reviews response is not a list")
        reviews.extend(batch)
        if len(batch) < 100:
            return reviews
        page += 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--author", required=True)
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    parser.add_argument("--api-url", default="https://api.github.com")
    args = parser.parse_args(argv)

    try:
        paths = changed_paths(args.base, args.head)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"HUMAN_REVIEW_ERROR diff failed: {exc}", file=sys.stderr)
        return 2
    protected = protected_changes(paths)
    if not protected:
        print("HUMAN_REVIEW_OK no_protected_paths")
        return 0
    if not args.token:
        print("HUMAN_REVIEW_ERROR GITHUB_TOKEN is required", file=sys.stderr)
        return 2
    try:
        reviews = fetch_reviews(
            api_url=args.api_url,
            repo=args.repo,
            pr=args.pr,
            token=args.token,
        )
    except (OSError, ValueError, RuntimeError, urllib.error.HTTPError) as exc:
        print(f"HUMAN_REVIEW_ERROR GitHub API failed: {exc}", file=sys.stderr)
        return 2
    approved = approved_by_human(
        reviews,
        head=args.head,
        author=args.author,
    )
    if not approved:
        print("HUMAN_REVIEW_MISSING")
        for path in protected:
            print(f"  protected: {path}")
        print(
            "need an APPROVED review from a non-author OWNER/MEMBER/COLLABORATOR "
            "on the current PR head SHA"
        )
        return 2
    print(f"HUMAN_REVIEW_OK approvers={','.join(approved)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
