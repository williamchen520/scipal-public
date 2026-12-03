"""C-03 static invariant tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_invariants import run


def make_root(tmp: Path) -> Path:
    (tmp / "contract").mkdir()
    spec = {"invariants": [{"id": f"I{i}", "statement": "", "scope": []} for i in range(1, 12)]}
    (tmp / "contract/hitl.spec.json").write_text(json.dumps(spec), encoding="utf-8")
    return tmp


class InvariantTests(unittest.TestCase):
    def test_clean_tree_passes_static(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = make_root(Path(raw))
            result = run(root)
            self.assertEqual(result["total"], 11)
            self.assertEqual(result["fail"], 0)
            self.assertEqual(result["pass"], 2)
            self.assertEqual(result["skipped"], 2)
            self.assertEqual(result["manual"], 7)

    def test_i2_blocks_arbitration_import(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = make_root(Path(raw))
            (root / "services/arbitration").mkdir(parents=True)
            (root / "services/arbitration/bad.py").write_text("import services.claims\n", encoding="utf-8")
            result = run(root)
            by_id = {item["id"]: item for item in result["results"]}
            self.assertEqual(by_id["I2"]["status"], "fail")

    def test_i3_blocks_arbitration_write(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = make_root(Path(raw))
            (root / "services/agents").mkdir(parents=True)
            (root / "services/agents/bad.py").write_text(
                "SQL = 'INSERT INTO arbitration.cases VALUES (1)'\n", encoding="utf-8"
            )
            result = run(root)
            by_id = {item["id"]: item for item in result["results"]}
            self.assertEqual(by_id["I3"]["status"], "fail")


if __name__ == "__main__":
    unittest.main()
