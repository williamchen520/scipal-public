#!/usr/bin/env python3
"""Build a sanitized project source zip for a Zenodo/GitHub release.

Only git-tracked files are considered. Private data/document/paper directories
are excluded. Secret scan and file-size checks must pass before a zip is written.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import json
import re
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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
    "docs/validation/", "docs/audits/", "docs/bulk-change-",
)
EXCLUDED_EXACT = {".codebuddy", ".worktrees", "release-tests.log", "x.db"}
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"SCIPAL_[A-Z0-9_]*(?:TOKEN|KEY|SECRET)\s*=\s*[^\s#]+"),
]
PLACEHOLDERS = ("replace", "your_", "example", "dummy", "test", "xxx", "***", "...", "changeme", "change_me", "here", "${", "<", "你的", "填", "akiaabcdefghijklmnop")
MAX_BYTES = 5 * 1024 * 1024


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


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
        return [f"large file: {rel} ({path.stat().st_size} bytes)"]
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        return [f"unreadable: {rel}: {exc}"]
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//", "--")):
            continue
        if any(token in line.lower() for token in PLACEHOLDERS):
            continue
        if any(pattern.search(line) for pattern in SECRET_PATTERNS):
            problems.append(f"possible secret: {rel}:{lineno}")
            break
    return problems


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--output", default="dist")
    parser.add_argument("--test-record", default="")
    args = parser.parse_args()
    if not (args.dry_run or args.build):
        parser.error("choose --dry-run or --build")
    files = [rel for rel in git("ls-files").splitlines() if rel.strip() and allowed(rel)]
    problems = []
    for rel in files:
        problems.extend(scan(ROOT / rel, rel))
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip().lstrip("\ufeff")
    commit = git("rev-parse", "HEAD").strip()
    summary = {"version": version, "commit": commit, "files": len(files), "problems": problems}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if problems:
        print("SNAPSHOT_REJECTED")
        return 1
    if args.dry_run:
        print("DRY_RUN_OK")
        return 0
    out_dir = ROOT / args.output
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"scipal-{version}-source.zip"
    test_record = {}
    if args.test_record and (ROOT / args.test_record).exists():
        test_record = json.loads((ROOT / args.test_record).read_text(encoding="utf-8"))
    manifest = {
        "schema_version": 1,
        "name": "SciPal",
        "version": version,
        "source_commit": commit,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "files": len(files),
        "test_record": test_record,
        "excluded": ["data", "documents", "papers", "images", "indexes", "logs", "reports", "worklogs", "docs/plans", "docs/validation", "docs/audits"],
    }
    notes = f"""# SciPal {version} — Research Preview

Source commit: `{commit}`

This is a sanitized source snapshot. It excludes private papers, corpus data,
documents, indexes, logs, reports, plans, and validation notes.

Known limitation: the claim-artifact DOI already exists separately; this project
release is a research preview, not a production distribution.
"""
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for rel in files:
            archive.write(ROOT / rel, rel)
        archive.writestr("RELEASE_MANIFEST.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr("RELEASE_NOTES.md", notes)
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    manifest["sha256"] = digest
    manifest_path = out_dir / f"scipal-{version}-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"BUILT {zip_path} sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
