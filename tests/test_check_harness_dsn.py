"""Preflight helper tests for Harness DSN configuration."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.check_harness_dsn import check, read_env_key


class HarnessDsnPreflightTest(unittest.TestCase):
    def test_reads_only_requested_env_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deploy.env"
            path.write_text(
                "SCIPAL_CORE_DSN=postgresql://core\n"
                "SCIPAL_HARNESS_DSN=postgresql://harness\n",
                encoding="utf-8",
            )
            self.assertEqual(
                read_env_key(path, "SCIPAL_HARNESS_DSN"),
                "postgresql://harness",
            )

    def test_missing_dsn_is_reported(self):
        result = check("")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "dsn_missing")


if __name__ == "__main__":
    unittest.main()
