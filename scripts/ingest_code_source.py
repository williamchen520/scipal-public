#!/usr/bin/env python3
"""B5 code source ingest: materialize source, then invoke code_rag.ingest."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from code_rag.source_ingest import materialize_source


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-type", choices=["github", "zenodo", "zip", "package"], required=True)
    parser.add_argument("--location", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--library-id", required=True)
    parser.add_argument("--language", choices=["python", "nextflow", "r", "rmd", "javascript", "typescript", "auto"], required=True)
    parser.add_argument("--ref", default="")
    parser.add_argument("--commit", default="")
    parser.add_argument("--package-version", default="")
    parser.add_argument("--dsn", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    source = materialize_source(
        args.source_type, args.location, args.work_dir,
        ref=args.ref, commit=args.commit, package_version=args.package_version,
    )
    print(json.dumps(source.to_dict(), ensure_ascii=False, indent=2))
    if args.dry_run:
        return 0
    if not args.dsn:
        raise SystemExit("--dsn is required unless --dry-run")
    command = [
        sys.executable, "-m", "code_rag.ingest",
        "--repo", source.repo_path,
        "--library-id", args.library_id,
        "--repo-url", source.repo_url,
        "--ref", source.ref,
        "--commit", source.commit_sha,
        "--source-type", source.source_type,
        "--archive-sha256", source.archive_sha256,
        "--language", args.language,
        "--dsn", args.dsn,
    ]
    return subprocess.call(command, cwd=str(ROOT))


if __name__ == "__main__":
    raise SystemExit(main())
