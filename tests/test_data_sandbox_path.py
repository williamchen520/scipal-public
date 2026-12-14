"""Data sandbox path boundary: absolute paths rejected."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from plugins.data_sandbox import policy


class DataSandboxPathTest(unittest.TestCase):
    def test_absolute_path_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "a.csv"
            path.write_text("a\n1\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                policy.load_table(str(path), root=root)

    def test_relative_path_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "a.csv"
            path.write_text("a\n1\n", encoding="utf-8")
            frame = policy.load_table("a.csv", root=root)
            self.assertEqual(len(frame), 1)


if __name__ == "__main__":
    unittest.main()
