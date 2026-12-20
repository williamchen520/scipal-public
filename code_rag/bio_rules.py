"""C6 BioCodeRules v0: deterministic package rules with evidence."""
from __future__ import annotations

from typing import Any

from code_rag.package_profile import PackageProfile


def _rule(rule_id: str, category: str, passed: bool, required: bool,
          evidence: dict[str, Any], message: str) -> dict[str, Any]:
    status = "PASS" if passed else "FAIL"
    return {
        "id": rule_id, "category": category, "status": status,
        "required": required, "evidence": evidence, "message": message,
    }


def evaluate_bio_rules(
    profile: PackageProfile, *, security_findings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    rules = [
        _rule(
            "manifest.present", "manifest", bool(profile.manifests), True,
            {"manifests": list(profile.manifests)},
            "package manifest found" if profile.manifests else "no package manifest",
        ),
        _rule(
            "version.declared", "version", bool(profile.version), True,
            {"version": profile.version},
            "package version declared" if profile.version else "version missing",
        ),
        _rule(
            "public_api.declared", "api", bool(profile.public_api), True,
            {"public_api": list(profile.public_api)},
            "public API declared" if profile.public_api else "public API empty",
        ),
        _rule(
            "environment.locked", "environment",
            bool(profile.environment.get("manifest_hash"))
            and str(profile.environment.get("manager") or "unknown") != "unknown",
            True,
            {"environment": dict(profile.environment)},
            "environment manifest recorded" if profile.environment.get("manifest_hash")
            else "environment is not locked",
        ),
        _rule(
            "tests.present", "tests", bool(profile.tests), True,
            {"tests": list(profile.tests)},
            "test targets found" if profile.tests else "no test targets",
        ),
        _rule(
            "license.declared", "license", bool(profile.license), True,
            {"license": profile.license},
            "license recorded" if profile.license else "license missing",
        ),
        _rule(
            "sbom.declared", "sbom", bool(profile.sbom.get("bomFormat")), False,
            {"sbom": "present" if profile.sbom.get("bomFormat") else "missing"},
            "SBOM present" if profile.sbom.get("bomFormat") else "SBOM missing",
        ),
        {
            "id": "data_contract.declared", "category": "data",
            "status": "N/A", "required": False,
            "evidence": {"reason": "data contracts are not extracted in PackageProfile v0"},
            "message": "not applicable in v0",
        },
        {
            "id": "security.scan", "category": "security",
            "status": "N/A" if security_findings is None
            else ("PASS" if not security_findings else "FAIL"),
            "required": False,
            "evidence": {"findings": list(security_findings or [])},
            "message": "security scan not provided" if security_findings is None
            else "security scan passed" if not security_findings else "security findings present",
        },
    ]
    blocking = [item["id"] for item in rules if item["status"] == "FAIL" and item["required"]]
    return {
        "status": "passed" if not blocking else "failed",
        "blocking": blocking, "rules": rules,
    }
