"""Deterministic assertion evaluator (H1). No model calls."""
from __future__ import annotations

from typing import Any

from services.harness.contracts import AssertionResult


def _lookup(payload: Any, path: str) -> Any:
    current = payload
    for part in [item for item in path.split(".") if item]:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _sha256_like(value: Any) -> bool:
    text = str(value or "")
    return len(text) == 64 and all(ch in "0123456789abcdef" for ch in text.lower())


def _phase_output(actual: dict[str, Any], phase: str) -> str:
    validation = _as_dict(actual.get("validation"))
    phases = ["entrypoint", "tests"] if phase in {"", "all"} else [phase]
    chunks: list[str] = []
    for name in phases:
        step = _as_dict(validation.get(name))
        for key in ("stdout", "stderr"):
            text = str(step.get(key) or "")
            if text:
                chunks.append(text)
    return "\n".join(chunks)


def _expected_strings(value: Any) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return []


def evaluate_one(assertion: dict[str, Any], actual: Any) -> AssertionResult:
    name = str(assertion.get("name") or assertion.get("kind") or "assertion")
    kind = str(assertion.get("kind") or "exact")
    path = str(assertion.get("path") or "")
    observed = _lookup(actual, path) if path else actual
    if kind == "exact":
        expected = assertion.get("expected")
        passed = observed == expected
        return AssertionResult(name, kind, passed, expected, observed, "" if passed else "value mismatch")
    if kind == "range":
        low = assertion.get("min")
        high = assertion.get("max")
        try:
            numeric = float(observed)
            passed = (low is None or numeric >= float(low)) and (high is None or numeric <= float(high))
        except (TypeError, ValueError):
            passed = False
        return AssertionResult(name, kind, passed, {"min": low, "max": high}, observed, "" if passed else "out of range")
    if kind in {"metric_range", "bio_metric_range"}:
        low = assertion.get("min")
        high = assertion.get("max")
        try:
            numeric = float(observed)
            passed = (low is None or numeric >= float(low)) and (high is None or numeric <= float(high))
        except (TypeError, ValueError):
            passed = False
        return AssertionResult(name, kind, passed, {"min": low, "max": high}, observed, "" if passed else "out of range")
    if kind == "artifact_sha256":
        artifact_id = str(assertion.get("artifact_id") or "")
        expected = str(assertion.get("expected") or assertion.get("sha256") or "")
        refs = (actual or {}).get("artifact_refs") if isinstance(actual, dict) else None
        passed = any(
            isinstance(item, dict)
            and str(item.get("artifact_id") or "") == artifact_id
            and str(item.get("sha256") or "") == expected
            for item in (refs or [])
        )
        return AssertionResult(name, kind, passed, expected, refs, "" if passed else "artifact hash mismatch")
    if kind == "artifact_role":
        artifact_id = str(assertion.get("artifact_id") or "")
        expected = str(assertion.get("expected") or assertion.get("role") or "")
        refs = (actual or {}).get("artifact_refs") if isinstance(actual, dict) else None
        passed = any(
            isinstance(item, dict)
            and str(item.get("artifact_id") or "") == artifact_id
            and str(item.get("role") or "") == expected
            for item in (refs or [])
        )
        return AssertionResult(name, kind, passed, expected, refs, "" if passed else "artifact role mismatch")
    if kind == "materialization_files":
        document = _as_dict(actual)
        bundle = _as_dict(document.get("bundle"))
        rows = bundle.get("files")
        expected = assertion.get("expected")
        paths: list[str] = []
        valid = isinstance(rows, list) and bool(rows)
        if valid:
            for row in rows:
                if not isinstance(row, dict):
                    valid = False
                    continue
                path = str(row.get("path") or "")
                size = row.get("size")
                if (
                    not path
                    or not _sha256_like(row.get("sha256"))
                    or type(size) is not int
                    or size < 0
                ):
                    valid = False
                paths.append(path)
        unique = len(paths) == len(set(paths))
        paths.sort()
        expected_match = True
        expected_value: Any = {"workspace_files_verified": True}
        if expected is not None:
            expected_list = (
                sorted(str(item) for item in expected)
                if isinstance(expected, (list, tuple))
                else []
            )
            expected_value = expected_list
            expected_match = isinstance(expected, (list, tuple)) and paths == expected_list
        verified = (
            _as_dict(
                _as_dict(document.get("validation")).get("provenance")
            ).get("workspace_files_verified")
            is True
        )
        passed = bool(valid and unique and expected_match and verified)
        reason = ""
        if not passed:
            if not verified:
                reason = "workspace file verification did not pass"
            elif not expected_match:
                reason = "materialized file paths do not match expected"
            else:
                reason = "invalid or duplicate bundle file entries"
        return AssertionResult(
            name, kind, passed, expected_value, paths, reason
        )
    if kind == "materialization_entrypoint":
        document = _as_dict(actual)
        bundle = _as_dict(document.get("bundle"))
        entrypoint = _as_dict(bundle.get("entrypoint"))
        command = bundle.get("run_command")
        validation_entry = _as_dict(
            _as_dict(document.get("validation")).get("entrypoint")
        )
        expected = assertion.get("expected")
        target = str(entrypoint.get("target") or "")
        expected_match = expected is None or target == str(expected)
        command_present = bool(
            isinstance(command, list)
            and command
            and all(isinstance(item, str) and item for item in command)
        )
        entry_status = str(validation_entry.get("status") or "")
        executed = bool(validation_entry.get("executed"))
        passed = bool(
            command_present
            and expected_match
            and entry_status == "passed"
            and executed
        )
        reason = ""
        if not passed:
            if not command_present:
                reason = "bundle has no run command"
            elif not expected_match:
                reason = "entrypoint target mismatch"
            elif entry_status != "passed":
                reason = "entrypoint execution did not pass"
            else:
                reason = "entrypoint was not executed"
        observed = {
            "target": target,
            "run_command": command if isinstance(command, list) else [],
            "entrypoint_status": entry_status,
            "executed": executed,
        }
        return AssertionResult(
            name,
            kind,
            passed,
            str(expected) if expected is not None else "executed",
            observed,
            reason,
        )
    if kind == "materialization_dependencies":
        document = _as_dict(actual)
        validation = _as_dict(document.get("validation"))
        dependencies = _as_dict(document.get("dependencies")) or _as_dict(
            validation.get("dependencies")
        )
        expected = assertion.get("expected")
        expected_valid = expected is None or isinstance(expected, (list, tuple))
        expected_names = (
            [str(item) for item in expected]
            if isinstance(expected, (list, tuple))
            else []
        )
        installed = _as_dict(dependencies.get("installed"))
        missing = [str(item) for item in (dependencies.get("missing") or [])]
        status = str(dependencies.get("status") or "")
        expected_present = all(name in installed for name in expected_names)
        passed = bool(
            status in {"passed", "not_applicable"}
            and not missing
            and expected_present
            and expected_valid
        )
        reason = ""
        if not passed:
            if missing:
                reason = "missing dependencies: " + ", ".join(sorted(missing))
            elif status not in {"passed", "not_applicable"}:
                reason = "dependency check did not pass"
            elif not expected_present:
                reason = "expected dependency was not installed"
            elif not expected_valid:
                reason = "expected dependency list must be an array"
        observed = {
            "status": status,
            "missing": sorted(missing),
            "installed": sorted(installed),
        }
        return AssertionResult(
            name, kind, passed, expected_names, observed, reason
        )
    if kind == "materialization_execution":
        document = _as_dict(actual)
        validation = _as_dict(document.get("validation"))
        entrypoint = _as_dict(validation.get("entrypoint"))
        tests = _as_dict(validation.get("tests"))
        require_entrypoint = bool(assertion.get("require_entrypoint", True))
        require_tests = bool(assertion.get("require_tests", True))
        validation_status = str(validation.get("status") or "")
        passed = validation_status == "passed"
        if require_entrypoint:
            passed = passed and (
                entrypoint.get("status") == "passed"
                and bool(entrypoint.get("executed"))
            )
        if require_tests:
            passed = passed and (
                tests.get("status") == "passed"
                and bool(tests.get("executed"))
            )
        observed = {
            "status": validation_status,
            "failure_code": str(validation.get("failure_code") or ""),
            "entrypoint_status": str(entrypoint.get("status") or ""),
            "entrypoint_executed": bool(entrypoint.get("executed")),
            "tests_status": str(tests.get("status") or ""),
            "tests_executed": bool(tests.get("executed")),
        }
        return AssertionResult(
            name,
            kind,
            passed,
            {
                "status": "passed",
                "require_entrypoint": require_entrypoint,
                "require_tests": require_tests,
            },
            observed,
            "" if passed else "materialization execution did not pass",
        )
    if kind == "materialization_artifacts":
        document = _as_dict(actual)
        validation = _as_dict(document.get("validation"))
        raw_artifacts = validation.get("artifacts")
        if not isinstance(raw_artifacts, list):
            raw_artifacts = document.get("artifacts")
        artifacts = raw_artifacts if isinstance(raw_artifacts, list) else []
        paths: list[str] = []
        valid = True
        for item in artifacts:
            if not isinstance(item, dict):
                valid = False
                continue
            path = str(item.get("path") or "")
            if (
                not path
                or not _sha256_like(item.get("sha256"))
                or type(item.get("size")) is not int
                or item.get("size") < 0
            ):
                valid = False
            paths.append(path)
        paths.sort()
        expected = assertion.get("expected")
        mode = str(assertion.get("mode") or "subset")
        declared = (
            [str(item) for item in expected]
            if isinstance(expected, (list, tuple))
            else None
        )
        if declared is None:
            match = expected is None
        elif mode == "exact":
            match = paths == sorted(declared)
        elif mode == "subset":
            match = set(paths).issubset(set(declared))
        else:
            match = False
        passed = bool(valid and match)
        reason = ""
        if not passed:
            if not valid:
                reason = "invalid artifact metadata"
            elif mode not in {"subset", "exact"}:
                reason = "unsupported artifact mode"
            else:
                reason = "artifact paths outside the expected output range"
        return AssertionResult(
            name,
            kind,
            passed,
            declared if declared is not None else "valid artifact metadata",
            paths,
            reason,
        )
    if kind in {"output_contains", "output_not_contains"}:
        document = _as_dict(actual)
        phase = str(assertion.get("phase") or "all")
        output = _phase_output(document, phase)
        expected = _expected_strings(
            assertion.get("expected", assertion.get("contains"))
        )
        if kind == "output_contains":
            passed = bool(expected) and all(item in output for item in expected or [])
            reason = "" if passed else "expected output missing"
        else:
            passed = bool(expected) and not any(
                item in output for item in expected or []
            )
            reason = "" if passed else "forbidden output present"
        return AssertionResult(
            name,
            kind,
            passed,
            expected or [],
            output[-2000:],
            reason,
        )
    if kind == "evidence_source":
        expected = str(assertion.get("expected") or assertion.get("source_kind") or "")
        evidence = _lookup(actual, str(assertion.get("path") or "evidence_refs"))
        passed = any(
            isinstance(item, dict) and str(item.get("source_kind") or "") == expected
            for item in (evidence or [])
        )
        return AssertionResult(name, kind, passed, expected, evidence, "" if passed else "evidence source mismatch")
    if kind == "contains":
        expected = assertion.get("expected")
        try:
            passed = expected in observed
        except TypeError:
            passed = False
        return AssertionResult(name, kind, passed, expected, observed, "" if passed else "not contained")
    return AssertionResult(name, kind, False, assertion.get("expected"), observed, f"unknown assertion kind: {kind}")


def evaluate(assertions: tuple[dict[str, Any], ...] | list[dict[str, Any]], actual: Any) -> tuple[AssertionResult, ...]:
    return tuple(evaluate_one(assertion, actual) for assertion in assertions)
