"""H5.6: materialization assertion helpers and replay fingerprints."""
from __future__ import annotations

import hashlib
import json
from typing import Any

MATERIALIZATION_ACTUAL_SCHEMA = "scipal.harness_materialization.v1"

_FINGERPRINT_DEPENDENCY_FIELDS = (
    "status",
    "checked",
    "installed",
    "missing",
    "optional_skipped",
)
_FINGERPRINT_ENTRYPOINT_FIELDS = (
    "status",
    "failure_code",
    "exit_code",
    "executed",
)
_FINGERPRINT_TEST_FIELDS = (
    "status",
    "failure_code",
    "exit_code",
    "executed",
    "targets",
)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_strings(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return sorted(str(item) for item in value)


def materialization_view(actual: Any) -> dict[str, Any] | None:
    """Return the stable replay view of a materialization actual payload."""
    if (
        not isinstance(actual, dict)
        or actual.get("schema") != MATERIALIZATION_ACTUAL_SCHEMA
    ):
        return None
    validation = _as_dict(actual.get("validation"))
    dependencies = _as_dict(actual.get("dependencies")) or _as_dict(
        validation.get("dependencies")
    )
    entrypoint = _as_dict(actual.get("entrypoint")) or _as_dict(
        validation.get("entrypoint")
    )
    tests = _as_dict(actual.get("tests")) or _as_dict(validation.get("tests"))
    raw_artifacts = actual.get("artifacts")
    if not isinstance(raw_artifacts, list):
        raw_artifacts = validation.get("artifacts")
    artifacts = []
    for item in raw_artifacts or []:
        if not isinstance(item, dict):
            continue
        artifacts.append({
            "path": str(item.get("path") or ""),
            "sha256": str(item.get("sha256") or ""),
            "size": item.get("size"),
        })
    artifacts.sort(key=lambda item: (item["path"], item["sha256"]))
    installed = _as_dict(dependencies.get("installed"))
    return {
        "bundle_hash": str(
            actual.get("bundle_hash") or validation.get("bundle_hash") or ""
        ),
        "bundle_id": str(
            actual.get("bundle_id") or validation.get("bundle_id") or ""
        ),
        "status": str(validation.get("status") or actual.get("status") or "failed"),
        "failure_stage": str(actual.get("failure_stage") or ""),
        "failure_code": str(
            validation.get("failure_code") or actual.get("failure_code") or ""
        ),
        "image": str(validation.get("image") or ""),
        "image_id": str(validation.get("image_id") or ""),
        "dependencies": {
            "status": str(dependencies.get("status") or ""),
            "checked": _as_strings(dependencies.get("checked")),
            "installed": {
                str(key): str(value)
                for key, value in sorted(installed.items())
            },
            "missing": _as_strings(dependencies.get("missing")),
            "optional_skipped": _as_strings(
                dependencies.get("optional_skipped")
            ),
        },
        "entrypoint": {
            key: (
                bool(entrypoint.get(key))
                if key == "executed"
                else entrypoint.get(key)
                if key == "exit_code"
                else str(entrypoint.get(key) or "")
            )
            for key in _FINGERPRINT_ENTRYPOINT_FIELDS
        },
        "tests": {
            key: (
                _as_strings(tests.get(key))
                if key == "targets"
                else bool(tests.get(key))
                if key == "executed"
                else tests.get(key)
                if key == "exit_code"
                else str(tests.get(key) or "")
            )
            for key in _FINGERPRINT_TEST_FIELDS
        },
        "artifacts": artifacts,
    }


def materialization_digest(actual: Any) -> str:
    view = materialization_view(actual)
    if view is None:
        return ""
    encoded = json.dumps(
        view,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def compare_materialization_actuals(
    left: Any,
    right: Any,
) -> dict[str, Any] | None:
    """Compare two materialization actuals on replay-stable fields."""
    left_view = materialization_view(left)
    right_view = materialization_view(right)
    if left_view is None and right_view is None:
        return None
    changed: list[str] = []
    if left_view is None or right_view is None:
        changed.append("actual_kind")
    else:
        for key in sorted(set(left_view) | set(right_view)):
            if left_view.get(key) != right_view.get(key):
                changed.append(key)
    same_bundle_hash = bool(
        left_view
        and right_view
        and left_view.get("bundle_hash") == right_view.get("bundle_hash")
        and left_view.get("bundle_hash")
    )
    return {
        "applicable": True,
        "same": not changed,
        "same_bundle_hash": same_bundle_hash,
        "changed_fields": changed,
        "left_fingerprint": materialization_digest(left),
        "right_fingerprint": materialization_digest(right),
    }


def materialization_assertions(
    *,
    files: list[str] | tuple[str, ...] | None = None,
    entrypoint: str | None = None,
    dependencies: list[str] | tuple[str, ...] | None = None,
    artifacts: list[str] | tuple[str, ...] | None = None,
    artifact_mode: str = "subset",
    require_entrypoint: bool = True,
    require_tests: bool = True,
    output_contains: str | list[str] | tuple[str, ...] | None = None,
    output_not_contains: str | list[str] | tuple[str, ...] | None = None,
) -> tuple[dict[str, Any], ...]:
    """Build a standard H5.6 materialization assertion set."""
    assertions: list[dict[str, Any]] = [{
        "name": "materialization_files",
        "kind": "materialization_files",
        **({"expected": list(files)} if files is not None else {}),
    }]
    if require_entrypoint:
        assertions.append({
            "name": "materialization_entrypoint",
            "kind": "materialization_entrypoint",
            **({"expected": entrypoint} if entrypoint is not None else {}),
        })
    assertions.extend([
        {
            "name": "materialization_dependencies",
            "kind": "materialization_dependencies",
            "expected": list(dependencies or ()),
        },
        {
            "name": "materialization_execution",
            "kind": "materialization_execution",
            "require_entrypoint": require_entrypoint,
            "require_tests": require_tests,
        },
    ])
    if artifacts is not None:
        assertions.append({
            "name": "materialization_artifacts",
            "kind": "materialization_artifacts",
            "expected": list(artifacts),
            "mode": artifact_mode,
        })
    if output_contains is not None:
        assertions.append({
            "name": "output_contains",
            "kind": "output_contains",
            "expected": output_contains,
        })
    if output_not_contains is not None:
        assertions.append({
            "name": "output_not_contains",
            "kind": "output_not_contains",
            "expected": output_not_contains,
        })
    return tuple(assertions)
