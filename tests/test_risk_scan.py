# sql_guard: allow-file
# Test fixtures assert destructive SQL classification; they do not execute SQL.
from __future__ import annotations

import unittest

from scripts.risk_scan import classify_path, classify_text


class RiskScanTests(unittest.TestCase):
    def test_destructive_sql(self):
        findings = classify_text("db/001.sql", "DROP DATABASE scipal_bench;")
        self.assertTrue(any(f["domain"] == "database" and f["severity"] == "critical" for f in findings))

    def test_schema_change(self):
        findings = classify_text("db/002.sql", "CREATE TABLE audit (id int);")
        self.assertTrue(any(f["domain"] == "database" and f["severity"] == "high" for f in findings))

    def test_auth_reference(self):
        findings = classify_text("services/foo.py", "SELECT * FROM papers WHERE tenant_id = %s")
        self.assertTrue(any(f["domain"] == "auth" for f in findings))

    def test_retrieval_reference(self):
        findings = classify_text("code_rag/x.py", "embedding dimension must stay fixed")
        self.assertTrue(any(f["domain"] == "retrieval" for f in findings))

    def test_secret_reference(self):
        findings = classify_text("config.py", "BEGIN RSA PRIVATE KEY")
        self.assertTrue(any(f["domain"] == "secrets" and f["severity"] == "critical" for f in findings))

    def test_path_classification(self):
        self.assertIn("database", classify_path("migrations/001.sql"))
        self.assertIn("auth", classify_path("services/tenancy/web.py"))
        self.assertIn("retrieval", classify_path("code_rag/repomap.py"))


if __name__ == "__main__":
    unittest.main()
