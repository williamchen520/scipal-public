#!/usr/bin/env python3
"""B2 SiteRunner CLI: verify, submit, status, collect, cancel a signed bundle."""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.runtime.bio_runner import FixtureBioRunner
from services.runtime.nextflow_runner import NextflowBioRunner, NextflowConfig
from services.runtime.site_runner import SiteRunner


def _json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _runner(kind: str, scratch: str, nextflow_bin: str):
    if kind == "fixture":
        return FixtureBioRunner()
    return NextflowBioRunner(NextflowConfig(job_root=scratch, nextflow_bin=nextflow_bin))


def _site_runner(args):
    return SiteRunner(
        site=_json(args.site),
        public_key=Path(args.public_key).read_text(encoding="utf-8").strip(),
        scratch_root=args.scratch,
        runner=_runner(args.runner, args.scratch, getattr(args, "nextflow_bin", "nextflow")),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="SiteRunner signed-bundle runner")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("verify", "submit", "status", "collect", "cancel"):
        p = sub.add_parser(name)
        p.add_argument("--site", required=True)
        p.add_argument("--public-key", required=True)
        p.add_argument("--scratch", required=True)
        p.add_argument("--runner", choices=["fixture", "nextflow"], default="fixture")
        p.add_argument("--nextflow-bin", default="nextflow")
        if name in {"verify", "submit"}:
            p.add_argument("--bundle", required=True)
        if name in {"status", "collect", "cancel"}:
            p.add_argument("--runner-job-id", required=True)
    args = parser.parse_args()
    runner = _site_runner(args)
    if args.command == "verify":
        print(json.dumps(runner.verify(_json(args.bundle)), ensure_ascii=False, indent=2))
        return 0
    if args.command == "submit":
        print(json.dumps(runner.submit(_json(args.bundle)), ensure_ascii=False, indent=2))
        return 0
    if args.command == "status":
        print(json.dumps(dataclasses.asdict(runner.status(args.runner_job_id)), ensure_ascii=False, indent=2))
        return 0
    if args.command == "collect":
        print(json.dumps(dataclasses.asdict(runner.collect(args.runner_job_id)), ensure_ascii=False, indent=2))
        return 0
    if args.command == "cancel":
        print(json.dumps(dataclasses.asdict(runner.cancel(args.runner_job_id)), ensure_ascii=False, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
