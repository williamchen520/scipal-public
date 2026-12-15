#!/usr/bin/env python3
"""B2b SiteRunner outbound poller: claim one job (or loop) and complete it."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.runtime.bio_runner import FixtureBioRunner
from services.runtime.nextflow_runner import NextflowBioRunner, NextflowConfig
from services.runtime.site_runner_client import SiteRunnerClient


def main() -> int:
    parser = argparse.ArgumentParser(description="SiteRunner outbound claim loop")
    parser.add_argument("--api-url", required=True)
    parser.add_argument("--site-token", required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--public-key", required=True)
    parser.add_argument("--scratch", required=True)
    parser.add_argument("--runner", choices=["fixture", "nextflow"], default="fixture")
    parser.add_argument("--nextflow-bin", default="nextflow")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    runner = (FixtureBioRunner() if args.runner == "fixture"
              else NextflowBioRunner(NextflowConfig(job_root=args.scratch, nextflow_bin=args.nextflow_bin)))
    client = SiteRunnerClient(
        base_url=args.api_url,
        token=args.site_token,
        site=json.loads(Path(args.site).read_text(encoding="utf-8")),
        public_key=Path(args.public_key).read_text(encoding="utf-8").strip(),
        scratch_root=args.scratch,
        runner=runner,
    )
    if args.once:
        print(json.dumps(client.claim_once() or {}, ensure_ascii=False, indent=2))
        return 0
    return client.run_forever()


if __name__ == "__main__":
    raise SystemExit(main())
