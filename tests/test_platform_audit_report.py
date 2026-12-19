"""K7.3: operational audit report."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint
from services.runtime.platform_audit_report import build_audit_report


class AuditReportTest(unittest.TestCase):
    def test_build_report_counts_and_readiness(self):
        report = build_audit_report("ws_1", {"status": "not_ready", "blockers": ["approved_tool_release"]},
                                    {"tool_contracts": [{"contract_id": "tc_1"}], "validations": [],
                                     "parameter_memories": [{"memory_id": "m1"}]},
                                    audit_chain={"ok": True, "checked": 2},
                                    gate_counts={"PASS": 2})
        self.assertEqual(report["workspace_id"], "ws_1")
        self.assertEqual(report["readiness"]["status"], "not_ready")
        self.assertEqual(report["counts"]["tool_contracts"], 1)
        self.assertIn("validations", report["recent"])
        self.assertEqual(report["counts"]["parameter_memories"], 1)
        self.assertTrue(report["audit_chain"]["ok"])
        self.assertEqual(report["gate_counts"]["PASS"], 2)


class AuditReportRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_route(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.platform_audit_report", return_value={"workspace_id": "ws_1"}) as report:
            response = self.client.get("/api/bio/platform/audit-report?limit=5")
        self.assertEqual(response.status_code, 200)
        report.assert_called_once_with("ws_1", limit=5)


if __name__ == "__main__":
    unittest.main()
