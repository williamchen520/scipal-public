from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path

from scripts.alert_health import check_backup, check_disk, check_queue


class AlertHealthTests(unittest.TestCase):
    def test_queue_without_dsn_is_skipped(self):
        self.assertEqual(check_queue("", 10), [])

    def test_missing_backup_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            alerts = check_backup(Path(tmp) / "missing", 26)
            self.assertEqual(alerts[0].rule, "backup_missing")

    def test_stale_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "backup.tar"
            path.write_text("x", encoding="utf-8")
            old = time.time() - 48 * 3600
            os.utime(path, (old, old))
            alerts = check_backup(Path(tmp), 26)
            self.assertEqual(alerts[0].rule, "backup_stale")

    def test_fresh_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "backup.tar"
            path.write_text("x", encoding="utf-8")
            self.assertEqual(check_backup(Path(tmp), 26), [])

    def test_disk_threshold(self):
        alerts = check_disk(Path("."), 0)
        self.assertEqual(alerts[0].rule, "disk_high")


if __name__ == "__main__":
    unittest.main()
