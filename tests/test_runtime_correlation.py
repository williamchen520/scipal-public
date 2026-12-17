"""P0.15 correlation schema checks."""

from __future__ import annotations

import unittest
from pathlib import Path

from services.rag_control.ledger import _evidence


class RuntimeCorrelationTest(unittest.TestCase):
    def test_migration_adds_correlation_columns(self):
        text = Path("deploy/sql/132_audit_correlation.sql").read_text(encoding="utf-8")
        for column in ("run_id", "plugin_id", "correlation_id", "task_id"):
            self.assertIn(column, text)
        self.assertIn("audit_events", text)
        self.assertIn("rag_evidence", text)

    def test_evidence_row_exposes_correlation(self):
        row = {
            "evidence_id": "ev_1", "run_id": "run_1", "plan_id": "p1",
            "step_id": "s1", "rag_id": "rag", "library_id": "lib", "snapshot": "",
            "source_path": "x.py", "start_line": 1, "end_line": 2,
            "content_hash": "sha256:x", "model_version": "m", "score": 0.5,
            "metadata": {}, "task_id": "task_1", "plugin_id": "code_rag",
            "correlation_id": "corr_1", "created_at": None,
        }
        value = _evidence(row)
        self.assertEqual(value["task_id"], "task_1")
        self.assertEqual(value["plugin_id"], "code_rag")
        self.assertEqual(value["correlation_id"], "corr_1")


if __name__ == "__main__":
    unittest.main()
