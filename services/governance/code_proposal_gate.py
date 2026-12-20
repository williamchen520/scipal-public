"""Deterministic gate for model-produced code proposals."""
from __future__ import annotations

from typing import Any, Iterable

from code_rag.bio_rules import evaluate_bio_rules
from code_rag.compatibility_gate import _checks
from code_rag.implement import validate_files
from code_rag.package_profile import PackageProfile
from services.runtime.code_attestation import (
    attestation_secret as configured_attestation_secret,
    proposal_sha256,
    verify_result,
)
from services.runtime.code_parameters import files_code_digest


def _get(proposal: Any, name: str, default: Any = None) -> Any:
    if isinstance(proposal, dict):
        return proposal.get(name, default)
    return getattr(proposal, name, default)


def evaluate_code_proposal(
    proposal: Any, *, target_paths: Iterable[str] = (),
    expected_snapshot: str = "", profile: PackageProfile | None = None,
    compatibility: dict[str, Any] | None = None,
    tests: Any = None, golden: Any = None,
    attestation_secret: str | None = None,
) -> dict[str, Any]:
    blocking: list[str] = []
    warnings: list[str] = []
    structural_errors: list[str] = []
    files = list(_get(proposal, "files") or [])
    if _get(proposal, "status") != "proposed":
        structural_errors.append("proposal status must be proposed")
    structural_errors.extend(validate_files(files, list(target_paths) or None))
    base_snapshot = str(_get(proposal, "base_snapshot") or "")
    if expected_snapshot and base_snapshot != expected_snapshot:
        structural_errors.append("proposal base_snapshot mismatch")
    citations = [str(item) for item in (_get(proposal, "citations") or [])]
    evidence_refs = list(_get(proposal, "evidence_refs") or [])
    known = {
        str(item.get("id") or "") for item in evidence_refs
        if isinstance(item, dict) and item.get("id")
    }
    if known and any(item not in known for item in citations):
        structural_errors.append("citations must reference known evidence ids")
    if known and not citations:
        structural_errors.append("citations required for evidenced proposals")
    code_digest = str(_get(proposal, "code_digest") or "")
    if not code_digest:
        structural_errors.append("code_digest is required")
    elif files and code_digest != files_code_digest(files):
        structural_errors.append("code_digest does not match files")
    if structural_errors:
        blocking.extend(structural_errors)
    if evidence_refs and not citations:
        warnings.append("proposal has evidence_refs without citations")

    bio_rules = None
    if profile is not None:
        bio_rules = evaluate_bio_rules(profile)
        if bio_rules["status"] == "failed":
            blocking.extend(f"bio_rules:{item}" for item in bio_rules["blocking"])

    test_summary = _checks(tests, "passed")
    golden_summary = _checks(golden, "matched")
    test_attested = False
    attestation_error = ""
    if tests is not None:
        if not isinstance(tests, dict) or not tests.get("attestation"):
            attestation_error = "attestation_required"
        else:
            secret = (
                attestation_secret if attestation_secret is not None
                else configured_attestation_secret()
            )
            if not secret:
                attestation_error = "attestation_secret_missing"
            elif not verify_result(tests, secret):
                attestation_error = "invalid_attestation"
            else:
                expected = proposal_sha256(files)
                actual = str((tests.get("provenance") or {}).get("proposal_sha256") or "")
                if not actual or actual != expected:
                    attestation_error = "proposal_digest_mismatch"
                else:
                    test_attested = True
        if not test_attested:
            warnings.append("tests_not_attested")
    if test_summary["provided"] and not test_summary["passed"] and test_attested:
        blocking.append("tests_failed")
    if golden_summary["provided"] and not golden_summary["passed"]:
        blocking.append("golden_failed")

    if compatibility is not None:
        if not compatibility.get("promotable"):
            warnings.append("compatibility_not_promotable")

    pending: list[str] = []
    if profile is None:
        pending.append("bio_rules_not_evaluated")
    if compatibility is None:
        pending.append("compatibility_not_evaluated")
    if not test_summary["provided"]:
        pending.append("tests_not_run")
    elif not test_attested:
        pending.append("tests_attestation_required")
    if not golden_summary["provided"]:
        pending.append("golden_not_run")
    promotion_ready = bool(
        not blocking and profile is not None
        and bio_rules and bio_rules["status"] == "passed"
        and compatibility is not None and compatibility.get("promotable")
        and test_summary["provided"] and test_summary["passed"] and test_attested
        and golden_summary["provided"] and golden_summary["passed"]
    )
    return {
        "status": "failed" if blocking else "passed",
        "blocking": blocking, "warnings": warnings, "pending": pending,
        "promotion_ready": promotion_ready,
        "structural": {"ok": not structural_errors, "errors": structural_errors},
        "bio_rules": bio_rules, "compatibility": compatibility,
        "tests": {
            **test_summary, "attested": test_attested,
            "attestation_error": attestation_error,
        },
        "golden": golden_summary,
    }
