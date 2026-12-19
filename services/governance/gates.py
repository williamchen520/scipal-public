"""Deterministic five-state gate results for Audit Chain v2."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

GATE_STATUSES = {"PASS", "FAIL", "INCOMPLETE", "UNKNOWN", "NOT_APPLICABLE"}
BLOCKING_STATUSES = {"FAIL", "INCOMPLETE", "UNKNOWN"}


class GateError(ValueError):
    def __init__(self, message: str, code: str = "gate_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class GateResult:
    rule_id: str
    status: str
    message: str = ""
    details: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.status not in GATE_STATUSES:
            raise GateError(f"invalid gate status: {self.status!r}", "invalid_gate_status")
        if not str(self.rule_id or "").strip():
            raise GateError("rule_id is required", "rule_id_required")

    @property
    def blocking(self) -> bool:
        return self.status in BLOCKING_STATUSES

    @property
    def verified(self) -> bool:
        return self.status == "PASS"

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "status": self.status,
            "message": self.message,
            "details": list(self.details),
            "blocking": self.blocking,
            "verified": self.verified,
        }


def gate_result(
    rule_id: str,
    status: str,
    message: str = "",
    details: Iterable[str] = (),
) -> GateResult:
    return GateResult(
        rule_id=rule_id,
        status=status,
        message=message,
        details=tuple(str(item) for item in details),
    )


def summarize_gate(results: Iterable[GateResult]) -> dict[str, Any]:
    items = list(results)
    counts = {status: 0 for status in sorted(GATE_STATUSES)}
    for item in items:
        counts[item.status] += 1
    blocking = [item.to_dict() for item in items if item.blocking]
    return {
        "ok": not blocking,
        "counts": counts,
        "blocking": blocking,
        "verified": sum(1 for item in items if item.verified),
    }


def code_release_gate_results(
    *,
    derivation_status: str,
    test_status: str,
    tests_present: bool,
    sbom_present: bool,
    license_present: bool,
    contract_bound: bool | None,
) -> list[GateResult]:
    """Deterministic gate results for the current code-release preconditions."""
    return [
        gate_result(
            "C-01",
            "PASS" if derivation_status in {"candidate", "approved"} else "FAIL",
            "derivation must be candidate or approved",
        ),
        gate_result(
            "C-02",
            "PASS" if test_status == "passed" else (
                "FAIL" if test_status == "failed" else "INCOMPLETE"
            ),
            "derivation tests must pass",
        ),
        gate_result(
            "C-03",
            "PASS" if tests_present else "INCOMPLETE",
            "derivation test evidence is required",
        ),
        gate_result(
            "C-04",
            "PASS" if sbom_present else "INCOMPLETE",
            "SBOM is required",
        ),
        gate_result(
            "C-05",
            "PASS" if license_present else "INCOMPLETE",
            "license is required",
        ),
        gate_result(
            "C-06",
            "NOT_APPLICABLE" if contract_bound is None else (
                "PASS" if contract_bound else "INCOMPLETE"
            ),
            "a bound approved ToolContract is required when a contract is in use",
        ),
    ]
