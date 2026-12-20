"""C4 API/behaviour compatibility gate (pure evaluation, no promotion)."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from code_rag.package_profile import PackageProfile

PASS_STATUSES = {"pass", "passed", "ok", "match", "matched"}


def _api_map(profile: PackageProfile) -> dict[str, tuple[tuple[str, str], ...]]:
    result: dict[str, set[tuple[str, str]]] = {}
    for item in profile.public_api:
        result.setdefault(str(item["name"]), set()).add(
            (str(item.get("kind") or ""), str(item.get("path") or ""))
        )
    return {name: tuple(sorted(values)) for name, values in result.items()}


def api_diff(before: PackageProfile, after: PackageProfile) -> dict[str, Any]:
    old, new = _api_map(before), _api_map(after)
    removed = sorted(set(old) - set(new))
    added = sorted(set(new) - set(old))
    changed = sorted(name for name in set(old) & set(new) if old[name] != new[name])
    old_deps = {item["name"] for item in before.dependencies}
    new_deps = {item["name"] for item in after.dependencies}
    return {
        "public_api_added": added,
        "public_api_removed": removed,
        "public_api_changed": changed,
        "dependencies_added": sorted(new_deps - old_deps),
        "dependencies_removed": sorted(old_deps - new_deps),
        "breaking": bool(removed or changed),
        "version_changed": before.version != after.version,
    }


def _checks(value: Any, key: str) -> dict[str, Any]:
    if value is None:
        return {"provided": False, "passed": False, "total": 0, "failed": []}
    if isinstance(value, bool):
        return {"provided": True, "passed": value, "total": 1,
                "failed": [] if value else ["<result>"]}
    if isinstance(value, dict):
        if key in value or "passed" in value or "status" in value:
            items = [value]
        else:
            items = [{"name": str(name), "passed": bool(item)}
                     for name, item in value.items()]
    else:
        items = list(value)
    failed = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            item = {"name": str(index), "passed": bool(item)}
        name = str(item.get("name") or item.get("case") or index)
        status = str(item.get("status") or "").lower()
        passed = bool(item.get(key, item.get("passed", status in PASS_STATUSES)))
        if not passed:
            failed.append(name)
    return {"provided": bool(items), "passed": not failed, "total": len(items),
            "failed": failed}


def _profile_ref(profile: PackageProfile) -> dict[str, str]:
    return {
        "package_name": profile.package_name, "version": profile.version,
        "language": profile.language, "snapshot_id": profile.snapshot_id,
        "commit": profile.commit, "profile_digest": profile.profile_digest,
    }


def _plan_ref(plan: dict[str, Any] | None) -> dict[str, Any] | None:
    if plan is None:
        return None
    raw = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {
        "operation": plan.get("operation"), "status": plan.get("status"),
        "digest": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
    }


def evaluate_compatibility(
    before: PackageProfile, after: PackageProfile, *,
    tests: Any = None, golden: Any = None, plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    diff = api_diff(before, after)
    test_summary = _checks(tests, "passed")
    golden_summary = _checks(golden, "matched")
    reasons: list[str] = []
    if diff["public_api_removed"]:
        reasons.append("public API removed: " + ", ".join(diff["public_api_removed"]))
    if diff["public_api_changed"]:
        reasons.append("public API signature changed: " + ", ".join(diff["public_api_changed"]))
    if not test_summary["provided"]:
        reasons.append("test results not provided")
    elif not test_summary["passed"]:
        reasons.append("tests failed: " + ", ".join(test_summary["failed"]))
    if not golden_summary["provided"]:
        reasons.append("golden output not provided")
    elif not golden_summary["passed"]:
        reasons.append("golden output mismatch: " + ", ".join(golden_summary["failed"]))
    if diff["breaking"]:
        verdict = "breaking"
    elif (
        (test_summary["provided"] and not test_summary["passed"])
        or (golden_summary["provided"] and not golden_summary["passed"])
    ):
        verdict = "blocked"
    elif not test_summary["provided"] or not golden_summary["provided"]:
        verdict = "incomplete"
    else:
        verdict = "compatible"
    return {
        "verdict": verdict, "promotable": verdict == "compatible",
        "reasons": reasons, "api_diff": diff,
        "tests": test_summary, "golden": golden_summary,
        "before": _profile_ref(before), "after": _profile_ref(after),
        "plan": _plan_ref(plan),
    }


class CompatibilityGate:
    def evaluate(self, before: PackageProfile, after: PackageProfile, **kwargs: Any) -> dict[str, Any]:
        return evaluate_compatibility(before, after, **kwargs)
