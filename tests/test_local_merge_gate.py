"""Local merge gate credential v2 tests."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from scripts.approve_exception import (
    append_audit,
    build_credential,
    credential_digest,
    main as approve_main,
    validate_reason,
    verify_credential,
)
from scripts.local_merge_gate import (
    DEPENDENCY_FILES,
    GATE_FILES,
    _report_digest,
    build_report,
    gate_change_files,
    governance_gate_report,
    ratchet_increase_reasons,
    test_manifest_policy_errors,
    validate_exception_credential,
    verify_report,
)


def _gate_files() -> dict[str, str]:
    return {path: "g" * 64 for path in GATE_FILES}


def _dependency_files() -> dict[str, str]:
    return {path: "d" * 64 for path in DEPENDENCY_FILES}


def _report(pre002=None, governance_gate=None, exception_approval=None) -> dict:
    return build_report(
        commit="a" * 40,
        tree="b" * 40,
        base="dev",
        merge_base_sha="c" * 40,
        status="passed",
        local_ci_exit_code=0,
        summary={
            "status": "pass",
            "exit_code": 0,
            "tests_run": 3,
            "tests_skipped": 0,
            "failures": 0,
            "errors": 0,
        },
        gate_files=_gate_files(),
        dependency_files=_dependency_files(),
        test_target_sha256="e" * 64,
        test_target_count=3,
        exception_approval=exception_approval,
        pre002=pre002,
        governance_gate=governance_gate,
        generated_at="2026-12-27T00:00:00+00:00",
    )


def _verify(report: dict, *, clean: bool = True) -> list[str]:
    return verify_report(
        report,
        commit="a" * 40,
        tree="b" * 40,
        merge_base_sha="c" * 40,
        clean=clean,
        gate_files=_gate_files(),
        dependency_files=_dependency_files(),
        test_target_sha256="e" * 64,
        test_target_count=3,
    )


class LocalMergeGateTests(unittest.TestCase):
    def test_valid_report(self) -> None:
        self.assertEqual(_verify(_report()), [])

    def test_rejects_stale_commit_and_dirty_tree(self) -> None:
        report = _report()
        report["head_sha"] = "old"
        errors = _verify(report, clean=False)
        self.assertTrue(any("head_sha" in item for item in errors))
        self.assertTrue(any("dirty" in item for item in errors))

    def test_rejects_gate_hash_and_report_digest_tampering(self) -> None:
        report = _report()
        report["gate_script_sha256"] = "bad"
        self.assertTrue(any("gate_script_sha256" in item for item in _verify(report)))

        report = _report()
        report["tests_run"] = 99
        self.assertTrue(any("report_sha256" in item for item in _verify(report)))

    def test_rejects_legacy_v1_report(self) -> None:
        report = _report()
        report["schema"] = "scipal.local_merge_gate.v1"
        errors = _verify(report)
        self.assertTrue(any("schema" in item for item in errors))

    def test_rejects_failed_runner_counts(self) -> None:
        report = _report()
        report["failures"] = 1
        report["report_sha256"] = _report_digest(report)
        errors = _verify(report)
        self.assertTrue(any("failures or errors" in item for item in errors))

    def test_report_records_pre002_policy(self) -> None:
        pre002 = {
            "policy_version": "pre002-v2",
            "decision": "PASS",
            "risk": {"approval_required": False, "approval_source": ""},
        }
        report = _report(pre002)
        self.assertEqual(report["pre002"], pre002)
        self.assertEqual(_verify(report), [])

    def test_verify_rejects_blocked_pre002_report(self) -> None:
        pre002 = {
            "policy_version": "pre002-v2",
            "decision": "BLOCK",
            "risk": {"approval_required": True, "approval_source": ""},
        }
        errors = _verify(_report(pre002))
        self.assertTrue(any("pre002" in item for item in errors))

    def test_signed_exception_approves_pre002_risk(self) -> None:
        pre002 = {
            "policy_version": "pre002-v2",
            "decision": "BLOCK",
            "risk": {"approval_required": True, "approval_source": ""},
        }
        report = _report(
            pre002,
            exception_approval={"category": "other", "entrypoint": "human-cli"},
        )
        self.assertEqual(_verify(report), [])

    def test_report_records_governance_gate_and_requires_approval(self) -> None:
        governance = {
            "schema": "scipal.local_merge_gate.governance.v1",
            "blocked": True,
            "approval_required": True,
            "triggers": [
                {
                    "id": "contract_lock",
                    "name": "契约锁定",
                    "reason": "API/表结构/JSON 契约变更",
                    "path_hit": True,
                    "op_hit": False,
                    "line_hit": False,
                }
            ],
            "paths": ["contract/capabilities/demo.json"],
        }
        report = _report(governance_gate=governance)
        self.assertEqual(report["governance_gate"], governance)
        errors = _verify(report)
        self.assertTrue(
            any("governance_gate blocked" in item for item in errors)
        )
        pre002 = {
            "policy_version": "pre002-v2",
            "decision": "PASS",
            "risk": {"approval_required": True, "approval_source": "env"},
        }
        self.assertEqual(
            _verify(_report(pre002, governance_gate=governance)), []
        )
        self.assertEqual(
            _verify(
                _report(
                    governance_gate=governance,
                    exception_approval={"category": "gate_change"},
                )
            ),
            [],
        )

    def test_governance_gate_report_records_contract_lock(self) -> None:
        report = governance_gate_report(["routes/bio.py"])
        self.assertEqual(
            report["schema"], "scipal.local_merge_gate.governance.v1"
        )
        self.assertTrue(report["blocked"])
        self.assertIn(
            "contract_lock", [item["id"] for item in report["triggers"]]
        )

    def test_ratchet_increase_reasons(self) -> None:
        baseline = {"uncovered_routes": 4, "uncovered_ratchet": 4}
        reasons = ratchet_increase_reasons(
            {"uncovered_routes": 5, "uncovered_ratchet": 5}, baseline
        )
        self.assertTrue(any("uncovered_routes" in item for item in reasons))
        self.assertTrue(any("uncovered_ratchet" in item for item in reasons))
        self.assertEqual(
            ratchet_increase_reasons(
                {"uncovered_routes": 4, "uncovered_ratchet": 4}, baseline
            ),
            [],
        )
        self.assertTrue(ratchet_increase_reasons({}, baseline))

    def test_rejects_wrong_python_version(self) -> None:
        report = _report()
        report["python_version"] = "3.11.9"
        report["report_sha256"] = _report_digest(report)
        errors = _verify(report)
        self.assertTrue(any("Python version" in item for item in errors))

    def test_gate_change_files_detects_script_or_rule_edits(self) -> None:
        baseline = _gate_files()
        changed = dict(baseline)
        changed["scripts/local_merge_gate.py"] = "x" * 64
        changed["tests/test_layers.json"] = "y" * 64
        self.assertEqual(
            gate_change_files(changed, baseline),
            ["scripts/local_merge_gate.py", "tests/test_layers.json"],
        )
        self.assertEqual(gate_change_files(baseline, baseline), [])

    def test_test_manifest_additions_are_allowed(self) -> None:
        layers = {
            "schema": "scipal.test_layers.v1",
            "default_layer": "unit",
            "layers": {"unit": {"run_in_pr": True}},
            "modules": {"test_a": "unit"},
        }
        suites = {
            "schema": "scipal.test_suites.v1",
            "default_suite": "unit-default",
            "suites": {"unit-default": {"run_mode": "default"}},
            "env_gated": [{"id": "test_a.A.test_x", "suite": "env-pg"}],
        }
        current_layers = json.loads(json.dumps(layers))
        current_layers["modules"]["test_b"] = "unit"
        current_suites = json.loads(json.dumps(suites))
        current_suites["env_gated"].append({"id": "test_b.B.test_y", "suite": "env-pg"})
        current_suites["suites"]["env-pg"] = {"run_mode": "explicit"}
        self.assertEqual(
            test_manifest_policy_errors(layers, current_layers, suites, current_suites),
            [],
        )

    def test_test_manifest_removals_or_changes_require_approval(self) -> None:
        layers = {
            "schema": "scipal.test_layers.v1",
            "default_layer": "unit",
            "layers": {"unit": {"run_in_pr": True}},
            "modules": {"test_a": "unit"},
        }
        suites = {
            "schema": "scipal.test_suites.v1",
            "default_suite": "unit-default",
            "suites": {"unit-default": {"run_mode": "default"}},
            "env_gated": [{"id": "test_a.A.test_x", "suite": "env-pg"}],
        }
        errors = test_manifest_policy_errors(
            layers,
            {"schema": "scipal.test_layers.v1", "default_layer": "unit", "layers": {}, "modules": {}},
            suites,
            dict(suites, env_gated=[]),
        )
        self.assertTrue(any("test_a" in item for item in errors))
        self.assertTrue(any("env gate" in item for item in errors))


class ExceptionApprovalTests(unittest.TestCase):
    def _credential(self) -> tuple[dict, str]:
        passphrase = "correct horse battery staple"
        return build_credential(
            pr=1,
            head_sha="a" * 40,
            base="dev",
            category="gate_change",
            reason="local gate script change requires human approval",
            passphrase=passphrase,
            actor="human",
            created_at="2026-12-27T00:00:00+00:00",
        ), passphrase

    def test_credential_verification_rejects_wrong_passphrase_and_tamper(self) -> None:
        credential, passphrase = self._credential()
        self.assertTrue(verify_credential(credential, passphrase))
        self.assertFalse(verify_credential(credential, "wrong passphrase"))
        credential["head_sha"] = "b" * 40
        self.assertFalse(verify_credential(credential, passphrase))

    def test_non_interactive_write_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch("sys.stdin.isatty", return_value=False):
                code = approve_main([
                    "--pr", "1",
                    "--head-sha", "a" * 40,
                    "--reason", "local gate change",
                    "--credential-dir", str(root / "credentials"),
                    "--audit-log", str(root / "audit.jsonl"),
                ])
            self.assertEqual(code, 2)
            self.assertFalse((root / "credentials").exists())
            self.assertFalse((root / "audit.jsonl").exists())

    def test_human_cli_writes_credential_and_audit_log(self) -> None:
        passphrase = "correct horse battery staple"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch("sys.stdin.isatty", return_value=True), mock.patch(
                "scripts.approve_exception.getpass.getpass",
                side_effect=[passphrase, passphrase],
            ):
                code = approve_main([
                    "--pr", "1",
                    "--head-sha", "a" * 40,
                    "--base", "dev",
                    "--category", "gate_change",
                    "--reason", "local gate script change requires human approval",
                    "--credential-dir", str(root / "credentials"),
                    "--audit-log", str(root / "audit.jsonl"),
                ])
            self.assertEqual(code, 0)
            credentials = list((root / "credentials").glob("*.json"))
            self.assertEqual(len(credentials), 1)
            credential = json.loads(credentials[0].read_text(encoding="utf-8"))
            self.assertTrue(verify_credential(credential, passphrase))
            audit = json.loads((root / "audit.jsonl").read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(audit["entrypoint"], "human-cli")
            self.assertEqual(audit["credential_sha256"], credential_digest(credential))
            self.assertNotIn("passphrase", json.dumps(audit).lower())

    def test_rejects_github_actions_quota_reason(self) -> None:
        with self.assertRaises(ValueError):
            validate_reason("gate_change", "GitHub Actions quota billing is insufficient")


class GateExceptionCredentialTests(unittest.TestCase):
    def _credential(self, root: Path) -> tuple[dict, str, Path]:
        passphrase = "correct horse battery staple"
        credential = build_credential(
            pr=1,
            head_sha="a" * 40,
            base="dev",
            category="gate_change",
            reason="local gate script change requires human approval",
            passphrase=passphrase,
            actor="human",
            created_at="2026-12-27T00:00:00+00:00",
        )
        audit = root / "audit.jsonl"
        append_audit(audit, credential, root / "credential.json")
        return credential, passphrase, audit

    def test_valid_exception_credential_with_human_cli_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            credential, passphrase, audit = self._credential(Path(tmp))
            self.assertEqual(
                validate_exception_credential(
                    credential,
                    commit="a" * 40,
                    base="dev",
                    passphrase=passphrase,
                    audit_log=audit,
                ),
                [],
            )

    def test_exception_credential_wrong_passphrase_or_head_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            credential, passphrase, audit = self._credential(Path(tmp))
            errors = validate_exception_credential(
                credential,
                commit="a" * 40,
                base="dev",
                passphrase="wrong passphrase",
                audit_log=audit,
            )
            self.assertTrue(any("signature" in item for item in errors))
            errors = validate_exception_credential(
                credential,
                commit="b" * 40,
                base="dev",
                passphrase=passphrase,
                audit_log=audit,
            )
            self.assertTrue(any("head_sha" in item for item in errors))

    def test_exception_credential_requires_matching_human_cli_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            credential, passphrase, _audit = self._credential(root)
            errors = validate_exception_credential(
                credential,
                commit="a" * 40,
                base="dev",
                passphrase=passphrase,
                audit_log=root / "missing-audit.jsonl",
            )
            self.assertTrue(any("audit entry" in item for item in errors))

    def test_policy_exception_credential_requires_opt_in(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            passphrase = "correct horse battery staple"
            credential = build_credential(
                pr=1,
                head_sha="a" * 40,
                base="dev",
                category="policy_exception",
                reason="coverage ratchet increase requires human approval",
                passphrase=passphrase,
                actor="human",
                created_at="2026-12-27T00:00:00+00:00",
            )
            audit = root / "audit.jsonl"
            append_audit(audit, credential, root / "credential.json")
            errors = validate_exception_credential(
                credential,
                commit="a" * 40,
                base="dev",
                passphrase=passphrase,
                audit_log=audit,
            )
            self.assertTrue(any("category" in item for item in errors))
            self.assertEqual(
                validate_exception_credential(
                    credential,
                    commit="a" * 40,
                    base="dev",
                    passphrase=passphrase,
                    audit_log=audit,
                    allowed_categories={
                        "gate_change",
                        "bootstrap",
                        "policy_exception",
                    },
                ),
                [],
            )

    def test_ed25519_credential_uses_external_public_key(self) -> None:
        key = Ed25519PrivateKey.generate()
        credential = build_credential(
            pr=1,
            head_sha="a" * 40,
            base="dev",
            category="gate_change",
            reason="external signer approval",
            passphrase="",
            signing_key=key,
            actor="human",
            created_at="2026-12-27T00:00:00+00:00",
        )
        with tempfile.TemporaryDirectory() as tmp:
            public_path = Path(tmp) / "public.pem"
            public_path.write_bytes(key.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            ))
            self.assertTrue(verify_credential(credential, public_key_path=public_path))
            self.assertFalse(verify_credential(credential))
            wrong = Ed25519PrivateKey.generate()
            wrong_path = Path(tmp) / "wrong.pem"
            wrong_path.write_bytes(wrong.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            ))
            self.assertFalse(verify_credential(credential, public_key_path=wrong_path))
            credential["reason"] = "tampered"
            self.assertFalse(verify_credential(credential, public_key_path=public_path))

    def test_external_signing_cli_writes_public_key_and_audit(self) -> None:
        key = Ed25519PrivateKey.generate()
        passphrase = "correct horse battery staple"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            private_path = root / "signing.pem"
            private_path.write_bytes(key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.BestAvailableEncryption(passphrase.encode("utf-8")),
            ))
            with mock.patch("sys.stdin.isatty", return_value=True), mock.patch(
                "scripts.approve_exception.getpass.getpass",
                return_value=passphrase,
            ):
                code = approve_main([
                    "--pr", "1",
                    "--head-sha", "a" * 40,
                    "--reason", "external signer approval",
                    "--signing-key", str(private_path),
                    "--credential-dir", str(root / "credentials"),
                    "--audit-log", str(root / "audit.jsonl"),
                ])
            self.assertEqual(code, 0)
            credential_path = next((root / "credentials").glob("pr-*.json"))
            public_path = next((root / "credentials").glob("pr-*.pub.pem"))
            credential = json.loads(credential_path.read_text(encoding="utf-8"))
            self.assertEqual(credential["signature_scheme"], "ed25519")
            self.assertTrue(verify_credential(credential, public_key_path=public_path))


if __name__ == "__main__":
    unittest.main()
