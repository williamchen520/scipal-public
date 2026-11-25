#!/usr/bin/env python3
"""Build a sanitized single-commit SciPal public snapshot.

This never mirrors private history. It copies an allowlisted tree, scans for
secrets/large files, writes PUBLIC-MIRROR.md, commits once, and optionally
force-pushes that orphan commit to scipal-public/main.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_MIRROR = "williamchen520/scipal-public"
DEFAULT_URL = f"https://github.com/{PUBLIC_MIRROR}.git"

ALLOWED_FILES = {
    ".dockerignore", ".dsh_rules", ".env.example", ".gitignore", ".vscode",
    "AGENTS.md", "ARCHITECTURE.json", "ARCHITECTURE.md", "ARCH_CONTRACT.json",
    "CITATION.cff", "CONTRIBUTING.md", "CONTRIBUTING.zh-CN.md", "LICENSE",
    "README.md", "README.zh-CN.md", "SECURITY.md", "THIRD_PARTY_NOTICES.md",
    "VERSION", "api_server.py", "api_server_factory.py", "batch_download_pmc.py",
    "batch_parse_new_papers.py", "build_abstracts_db.py", "contract_app.py",
    "download_bioinformatics_methods.py", "download_pmc_xml.py",
    "download_protocols.py", "download_pubmed_abstracts.py", "fetch_from_ncbi.py",
    "fetch_metadata.py", "import_zotero_metadata.py", "install.bat",
    "requirements-contract.txt", "requirements.txt", "self_check.py", "start.bat",
}
ALLOWED_DIRS = {
    ".githooks", ".github", "bio_viz", "build_db", "code_rag", "config", "contract",
    "contracts", "csl_styles", "database", "deploy", "docs_rag", "eval", "examples",
    "frontend", "mcp_server", "packages", "plugins", "prompts", "routes", "scripts",
    "services", "skills", "spec_exec", "tests", "utils", "validators",
}
ALLOWED_DOC_PREFIXES = ("docs/architecture/", "docs/releases/", "docs/sdd/")
EXCLUDED_PREFIXES = (
    "data/", "data_sandbox/", "documents/", "documents_xml/", "papers/", "images/",
    "indexes/", "logs/", "reports/", "worklogs/", "packs/", "artifacts/", "x",
    "docs/plans/", "docs/publish/", "docs/papers/", "docs/research/", "docs/experiments/",
    "docs/decisions/", "docs/learning/", "docs/archive/", "docs/archive_legacy/",
    "docs/legacy/", "docs/data-cards/", "docs/testing/", "docs/operations/",
)
EXCLUDED_EXACT = {
    ".github/workflows/public-sync.yml", ".codebuddy", ".worktrees", "release-tests.log",
    "x.db", "引用核验报告.md", "生物信息学方法数据库调研与建库指南.md",
}
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"SCIPAL_[A-Z0-9_]*(?:TOKEN|KEY|SECRET)\s*=\s*[^\s#]+"),
]
MAX_BYTES = 5 * 1024 * 1024


def git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args], cwd=cwd or ROOT,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def tracked_files() -> list[str]:
    return [line for line in git("ls-files").stdout.splitlines() if line.strip()]


def allowed(rel: str) -> bool:
    if rel in EXCLUDED_EXACT or any(rel.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
        return False
    if rel in ALLOWED_FILES:
        return True
    if rel.startswith(ALLOWED_DOC_PREFIXES):
        return True
    return rel.split("/", 1)[0] in ALLOWED_DIRS


def scan(path: Path, rel: str) -> list[str]:
    problems = []
    if path.stat().st_size > MAX_BYTES:
        problems.append(f"large file: {rel} ({path.stat().st_size} bytes)")
        return problems
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        return [f"unreadable: {path.name}: {exc}"]
    placeholders = ("replace", "your_", "example", "dummy", "test", "xxx", "***", "...", "changeme", "change_me", "here", "${", "<", "你的", "填", "akiaabcdefghijklmnop")
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//", "--")):
            continue
        if any(token in line.lower() for token in placeholders):
            continue
        if any(pattern.search(line) for pattern in SECRET_PATTERNS):
            problems.append(f"possible secret: {rel}:{lineno}")
            break
    return problems


def build_snapshot(dest: Path, source_commit: str) -> tuple[int, list[str]]:
    files = [rel for rel in tracked_files() if allowed(rel)]
    problems: list[str] = []
    for rel in files:
        src = ROOT / rel
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
        problems.extend(scan(target, rel))
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip() if (ROOT / "VERSION").exists() else "unknown"
    mirror = dest / "PUBLIC-MIRROR.md"
    mirror.write_text(
        "# Public code mirror\n\n"
        "This repository is a clean, public code snapshot of SciPal.\n\n"
        f"- Source: private development repository `williamchen520/sci-pal`\n"
        f"- Snapshot commit: `{source_commit}`\n"
        f"- Snapshot time: {datetime.now(timezone.utc).isoformat()}\n"
        f"- Version: `{version}`\n"
        "- No git history, no private papers, no manuscript drafts, no corpus data\n"
        "- Research preview, not production\n\n"
        "Issues and pull requests are disabled unless explicitly opened.\n",
        encoding="utf-8",
    )
    return len(files), problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--push", action="store_true")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--report", default="reports/public-sync-latest.json")
    args = parser.parse_args()
    if not args.dry_run and not args.push:
        print("choose --dry-run or --push")
        return 2
    source_commit = git("rev-parse", "HEAD").stdout.strip()
    with tempfile.TemporaryDirectory(prefix="scipal-public-") as tmp:
        dest = Path(tmp) / "snapshot"
        dest.mkdir()
        count, problems = build_snapshot(dest, source_commit)
        report = {
            "ok": not problems,
            "source_commit": source_commit,
            "files": count,
            "problems": problems,
            "pushed": False,
        }
        (ROOT / args.report).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"snapshot_files={count}")
        if problems:
            print("SNAPSHOT_REJECTED")
            for problem in problems:
                print(problem)
            return 1
        if args.dry_run:
            print(f"DRY_RUN_OK source={source_commit} files={count}")
            return 0
        token = os.environ.get("PUBLIC_SYNC_TOKEN", "").strip()
        if not token:
            print("PUBLIC_SYNC_TOKEN is required for --push")
            return 2
        git("init", "-q", "-b", "main", cwd=dest)
        git("config", "user.email", "public-sync@scipal.invalid", cwd=dest)
        git("config", "user.name", "SciPal Public Sync", cwd=dest)
        git("add", "-A", cwd=dest)
        git("commit", "-q", "-m", f"release: public snapshot {source_commit[:12]}", cwd=dest)
        url = args.url
        if "://" in url:
            scheme, rest = url.split("://", 1)
            url = f"{scheme}://x-access-token:{token}@{rest}"
        result = git("push", "--force", url, "HEAD:main", cwd=dest)
        if result.returncode != 0:
            print("PUSH_FAILED")
            print(result.stderr[-1000:])
            return 1
        report["pushed"] = True
        (ROOT / args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"PUBLIC_SYNC_OK commit={source_commit}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
