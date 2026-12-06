"""5B: scheduler task-trace retention."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path

from services.scheduler.task_trace import prune_old


class TaskTraceRetentionTests(unittest.TestCase):
    def test_prune_old_removes_only_expired(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "old.jsonl"
            new = root / "new.jsonl"
            old.write_text("{}\n", encoding="utf-8")
            new.write_text("{}\n", encoding="utf-8")
            expired = time.time() - 40 * 86400
            os.utime(old, (expired, expired))
            self.assertEqual(prune_old(root, days=30), 1)
            self.assertFalse(old.exists())
            self.assertTrue(new.exists())


if __name__ == "__main__":
    unittest.main()
