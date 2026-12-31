"""Compare two Harness runs (H4)."""
from __future__ import annotations

from typing import Any

from services.harness.contracts import TrialRun
from services.harness.materialization import compare_materialization_actuals


def compare_runs(left: TrialRun, right: TrialRun) -> dict[str, Any]:
    left_assertions = {item.name: item for item in left.assertions}
    right_assertions = {item.name: item for item in right.assertions}
    names = sorted(set(left_assertions) | set(right_assertions))
    assertions = []
    for name in names:
        a = left_assertions.get(name)
        b = right_assertions.get(name)
        assertions.append(
            {
                "name": name,
                "left_passed": a.passed if a else None,
                "right_passed": b.passed if b else None,
                "changed": bool(a and b and a.passed != b.passed),
                "left_actual": a.actual if a else None,
                "right_actual": b.actual if b else None,
            }
        )
    return {
        "left_run_id": left.run_id,
        "right_run_id": right.run_id,
        "left_status": left.status,
        "right_status": right.status,
        "same_status": left.status == right.status,
        "assertions": assertions,
        "changed_assertions": sum(1 for item in assertions if item["changed"]),
        "materialization": compare_materialization_actuals(
            left.result.get("actual"), right.result.get("actual")
        ),
    }
