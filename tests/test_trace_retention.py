"""B7 retention tests."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path

from scripts.trace_retention import old_jsonl_files


class TraceRetentionTests(unittest.TestCase):
    def test_old_jsonl_selection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "old.jsonl"
            new = root / "new.jsonl"
            old.write_text("{}", encoding="utf-8")
            new.write_text("{}", encoding="utf-8")
            old_time = time.time() - 10 * 86400
            os.utime(old, (old_time, old_time))
            selected = old_jsonl_files(root, 7)
            self.assertIn(old, selected)
            self.assertNotIn(new, selected)


if __name__ == "__main__":
    unittest.main()
