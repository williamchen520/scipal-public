"""LOG-08: no SQL literal ws_default in audit-bearing inserts."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERN = re.compile(r"VALUES[^\n]*'ws_default'")


class AuditWorkspaceLiteralTests(unittest.TestCase):
    def test_no_sql_values_default_workspace(self) -> None:
        found = []
        for path in (ROOT / "services").rglob("*.py"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            for line_no, line in enumerate(text.splitlines(), 1):
                if PATTERN.search(line):
                    found.append(f"{path.relative_to(ROOT)}:{line_no}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
