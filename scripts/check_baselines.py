"""Quality baselines ratchet: metrics may only stay equal or improve."""

from __future__ import annotations

import argparse
import os
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = Path("docs/architecture/baselines.json")
IMPORT_MAP = Path("docs/architecture/generated/import-map.json")
BUDGET = Path("docs/architecture/code-budget.json")
METRICS = ("modules", "cycles", "parse_errors", "internal_imports", "production_lines")


def collect(root: Path = ROOT) -> dict[str, int]:
    import sys as _sys
    _sys.path.insert(0, str(root))
    from scripts.code_budget import collect as collect_budget

    data = json.loads((root / IMPORT_MAP).read_text(encoding="utf-8"))
    stats = data.get("stats") or {}
    budget = collect_budget(root, json.loads((root / BUDGET).read_text(encoding="utf-8")))
    return {
        "modules": int(stats.get("modules") or 0),
        "cycles": int(stats.get("cycles") or 0),
        "parse_errors": int(stats.get("parse_errors") or 0),
        "internal_imports": int(stats.get("internal_imports") or 0),
        "production_lines": int(budget.get("lines") or 0),
    }


def regressions(current: dict, baseline: dict) -> list[str]:
    old = baseline.get("metrics") or {}
    return [
        f"{name}: {current.get(name, 0)} > baseline {old.get(name, 0)}"
        for name in METRICS
        if int(current.get(name, 0)) > int(old.get(name, 0))
    ]


def ratchet(current: dict, baseline: dict, accept_worse: bool = False) -> dict:
    old = baseline.setdefault("metrics", {})
    for name in METRICS:
        now = int(current.get(name, 0))
        was = int(old.get(name, now))
        if now > was and not accept_worse:
            raise ValueError(f"{name} worsened: {now} > {was}")
        old[name] = now
    baseline["schema_version"] = dt.date.today().isoformat()
    return baseline


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--accept-worse", action="store_true")
    parser.add_argument("--reason", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    current = collect(ROOT)
    path = ROOT / BASELINE
    baseline = json.loads(path.read_text(encoding="utf-8"))
    if args.accept_worse and os.environ.get("SCIPAL_BASELINE_APPROVED") != "1":
        print(
            "baseline: --accept-worse requires SCIPAL_BASELINE_APPROVED=1 "
            "and a dedicated baseline PR",
            file=sys.stderr,
        )
        return 2
    if args.write:
        try:
            ratchet(current, baseline, args.accept_worse)
        except ValueError as exc:
            print(f"ERROR {exc}")
            return 1
        path.write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path}")
        return 0
    bad = regressions(current, baseline)
    if args.json:
        print(json.dumps({"current": current, "regressions": bad}, ensure_ascii=False, indent=2))
    else:
        print(" ".join(f"{name}={current[name]}" for name in METRICS))
        for item in bad:
            print(f"REGRESSION {item}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
