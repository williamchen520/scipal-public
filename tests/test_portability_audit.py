"""P0.1 portability audit checks."""

from __future__ import annotations

import unittest

from scripts.portability_audit import audit


class PortabilityAuditTest(unittest.TestCase):
    def test_runtime_has_no_absolute_paths(self):
        self.assertEqual(audit()["absolute_path_hits"], [])

    def test_required_env_and_path_defaults_are_listed(self):
        report = audit()
        self.assertIn("SCIPAL_LLM_PROVIDER", report["env_example_variables"])
        self.assertIn("SCIPAL_DATA_DIR", report["path_defaults"])
        self.assertIn("SCIPAL_LOGS_DIR", report["path_defaults"])
        self.assertIn("postgres", report["local_services"])
        self.assertIn("ollama", report["local_services"])
