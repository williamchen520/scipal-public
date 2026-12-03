"""W1.1 audit scanner tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.cross_schema_write_guard import _new_findings, scan_tree


def _tree(files: dict[str, str]) -> Path:
    root = Path(tempfile.mkdtemp())
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root


class CrossSchemaBaselineTest(unittest.TestCase):
    def test_repo_baseline_has_no_new_findings(self):
        self.assertEqual(_new_findings(scan_tree()), [])


class CrossSchemaWriteTest(unittest.TestCase):
    def test_same_domain_unqualified_is_warning(self):
        root = _tree({"services/claims/x.py": 'SQL = "INSERT INTO claim_cards (claim_id) VALUES (%s)"\n'})
        findings = scan_tree(root)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].kind, "unqualified_same_domain")

    def test_cross_domain_write_is_blocking_candidate(self):
        root = _tree({"services/review/x.py": 'SQL = "INSERT INTO claims.claim_cards (claim_id) VALUES (%s)"\n'})
        findings = scan_tree(root)
        self.assertEqual(findings[0].kind, "cross_domain_write")

    def test_route_write_is_flagged(self):
        root = _tree({"routes/webhooks.py": 'SQL = "INSERT INTO public.audit_events (event_id) VALUES (%s)"\n'})
        findings = scan_tree(root)
        self.assertEqual(findings[0].kind, "route_write")

    def test_domain_owned_public_table_is_not_cross_domain(self):
        root = _tree({"services/review/x.py": 'SQL = "INSERT INTO public.evidence_rows (id) VALUES (%s)"\n'})
        self.assertEqual(scan_tree(root), [])

    def test_non_write_sql_is_ignored(self):
        root = _tree({"routes/read.py": 'SQL = "SELECT * FROM claims.claim_cards"\n'})
        self.assertEqual(scan_tree(root), [])


if __name__ == "__main__":
    unittest.main()
