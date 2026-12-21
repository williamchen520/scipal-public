"""DSH deployment isolation doctor tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.check_dsh_deployment_isolation import check


class DeploymentIsolationTest(unittest.TestCase):
    def test_clean_environment_passes(self):
        self.assertEqual(check({}), [])

    def test_forbidden_dsn_is_reported(self):
        issues = check({"SCIPAL_CORE_DSN": "postgresql://secret"})
        self.assertTrue(any("SCIPAL_CORE_DSN" in item for item in issues))

    def test_forbidden_key_in_api_env_file_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "api.env"
            path.write_text(
                "SCIPAL_API_BASE=https://scipal.example\n"
                "SCIPAL_CORE_DSN=postgresql://secret\n",
                encoding="utf-8",
            )
            issues = check({"SCIPAL_API_ENV_FILE": str(path)})
        self.assertTrue(any("SCIPAL_CORE_DSN" in item for item in issues))


if __name__ == "__main__":
    unittest.main()
