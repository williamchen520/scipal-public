"""DOS-10 inventory is runnable and key list queries carry a LIMIT."""

from __future__ import annotations

import unittest
from pathlib import Path

from scripts import audit_select_limits


class SelectLimitAuditTests(unittest.TestCase):
    def test_inventory_runs(self) -> None:
        hits = audit_select_limits.scan_tree()
        self.assertIsInstance(hits, list)

    def test_key_queries_have_limits(self) -> None:
        for path in (
            "services/protocols/pg_read.py",
            "services/evidence/reanchor.py",
            "services/audit/human_actions.py",
            "services/arbitration/store.py",
        ):
            text = Path(path).read_text(encoding="utf-8").upper()
            self.assertIn("LIMIT", text, path)


if __name__ == "__main__":
    unittest.main()
