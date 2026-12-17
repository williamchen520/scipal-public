"""P0.3 Personal bootstrap/doctor tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.bootstrap_personal import doctor, smoke
from scripts.config_template import write_env


class BootstrapPersonalTest(unittest.TestCase):
    def test_doctor_accepts_generated_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = write_env(Path(tmp) / ".env")
            report = doctor(env)
        self.assertTrue(report["ok"], report)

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


if __name__ == "__main__":
    unittest.main()
