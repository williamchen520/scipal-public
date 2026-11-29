#!/usr/bin/env python3
"""Seed core and bio Harness baselines into `harness.trials`.

Idempotent: `create_trial` uses ON CONFLICT DO NOTHING. This does not execute
runs or touch claims/publication/arbitration.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.harness.baselines import BASELINE_VERSION, all_trials  # noqa: E402
from services.harness.service import TrialService  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    trials = all_trials()
    if args.dry_run:
        for trial in trials:
            print(f"{trial.trial_id}: {trial.name}")
        print(f"baseline_version={BASELINE_VERSION} count={len(trials)}")
        return 0
    service = TrialService()
    for trial in trials:
        service.create_trial(trial)
    print(f"seeded={len(trials)} baseline_version={BASELINE_VERSION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
