"""W1.2 route SQL inventory tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.route_sql_audit import scan_tree


class RouteSqlAuditTest(unittest.TestCase):
    def test_counts_route_sql(self):
        root = Path(tempfile.mkdtemp())
        routes = root / "routes"
        routes.mkdir()
        (routes / "a.py").write_text('SQL = "SELECT * FROM abstracts"\n', encoding="utf-8")
        (routes / "b.py").write_text('def x():\n    return "UPDATE agent_tasks SET status=%s"\n', encoding="utf-8")
        hits = scan_tree(root)
        self.assertEqual(len(hits), 2)
        self.assertEqual({hit.path for hit in hits}, {"routes/a.py", "routes/b.py"})


if __name__ == "__main__":
    unittest.main()
