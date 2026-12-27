"""P0.3 Personal bootstrap/doctor tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.bootstrap_personal import doctor, smoke
from scripts.config_template import parse_template, write_env
from scripts.offline_release import (
    OfflineReleaseError,
    air_gap_report,
    environment_fingerprint,
    plan_rollback,
    plan_upgrade,
    verify_bundle,
)


class BootstrapPersonalTest(unittest.TestCase):
    def test_doctor_accepts_generated_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = write_env(Path(tmp) / ".env")
            report = doctor(env)
        self.assertTrue(report["ok"], report)

    def test_write_env_generates_audit_hmac_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = write_env(Path(tmp) / ".env")
            values = parse_template(env)
        self.assertEqual(len(values["SCIPAL_AUDIT_HMAC_KEY"]), 64)

    def test_doctor_rejects_missing_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = doctor(Path(tmp) / "missing.env")
        self.assertFalse(report["ok"])
        missing = [item for item in report["checks"] if item["name"] == "env_file"]
        self.assertFalse(missing[0]["ok"])

    def test_doctor_rejects_placeholder_secret(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = write_env(Path(tmp) / ".env")
            text = env.read_text(encoding="utf-8")
            env.write_text(
                text.replace(
                    "SCIPAL_SECRET_KEY=", "SCIPAL_SECRET_KEY=replace-with-"
                ),
                encoding="utf-8",
            )
            report = doctor(env)
        self.assertFalse(report["ok"])

    def test_offline_smoke_passes(self):
        self.assertTrue(smoke()["ok"])


class OfflineReleaseTest(unittest.TestCase):
    def _bundle(self, root: Path, install_text: str = "#!/usr/bin/env bash\nset -e\n"):
        (root / "install.sh").write_text(install_text, encoding="utf-8")
        app = root / "app"
        app.mkdir()
        payload = app / "app.py"
        payload.write_text("print('ok')\n", encoding="utf-8")
        item = {
            "path": "app/app.py",
            "size": payload.stat().st_size,
            "sha256": __import__("hashlib").sha256(payload.read_bytes()).hexdigest(),
        }
        (root / "manifest.json").write_text(
            __import__("json").dumps({"name": "test", "items": [item]}),
            encoding="utf-8",
        )
        return root, payload

    def test_bundle_verification_detects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, payload = self._bundle(Path(tmp))
            self.assertTrue(verify_bundle(root)["ok"])
            payload.write_text("print('tampered')\n", encoding="utf-8")
            result = verify_bundle(root)
        self.assertFalse(result["ok"])
        self.assertTrue(any("sha256 mismatch" in item for item in result["errors"]))

    def test_air_gap_report_flags_network_install_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _payload = self._bundle(Path(tmp))
            self.assertTrue(air_gap_report(root)["ok"])
            (root / "install.sh").write_text("curl https://example.invalid/x\n", encoding="utf-8")
            report = air_gap_report(root)
        self.assertFalse(report["ok"])
        self.assertIn("curl", report["network_commands"])

    def test_upgrade_and_rollback_plans_require_backup(self):
        plan = plan_upgrade(
            "1.0.0", "1.1.0", current_migrations=["001"], target_migrations=["001", "002"],
            backup_path="backups/pre-upgrade.dump",
        )
        self.assertEqual(plan["migrations"], ["002"])
        self.assertTrue(plan["backup_required"])
        self.assertEqual(plan["rollback"]["kind"], "offline_rollback_plan")
        with self.assertRaises(OfflineReleaseError):
            plan_upgrade("1.1.0", "1.0.0")
        with self.assertRaises(OfflineReleaseError):
            plan_rollback(target_version="1.1.0", previous_version="1.0.0")

    def test_environment_fingerprint_does_not_expose_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Path(tmp) / ".env"
            env.write_text(
                "SCIPAL_SECRET_KEY=example-secret-value\nSCIPAL_LLM_API_KEY=\n# comment\n",
                encoding="utf-8",
            )
            report = environment_fingerprint(env)
        self.assertIn("SCIPAL_SECRET_KEY", report["keys"])
        self.assertNotIn("SCIPAL_LLM_API_KEY", report["nonempty_keys"])
        self.assertNotIn("example-secret-value", str(report))
        self.assertEqual(len(report["fingerprint"]), 64)


if __name__ == "__main__":
    unittest.main()
