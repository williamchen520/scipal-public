"""5A-2 print ratchet tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.check_print_usage import scan


class PrintRatchetTests(unittest.TestCase):
    def test_counts_only_production_roots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "services").mkdir()
            (root / "routes").mkdir()
            (root / "mcp_server").mkdir()
            (root / "services" / "a.py").write_text("print('x')\nprint('y')\n", encoding="utf-8")
            (root / "routes" / "b.py").write_text("def f():\n    return 1\n", encoding="utf-8")
            (root / "mcp_server" / "c.py").write_text("print('z')\n", encoding="utf-8")
            (root / "services" / "demo.py").write_text("if __name__ == '__main__':\n    print('demo')\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "d.py").write_text("print('ignore')\n", encoding="utf-8")
            result = scan(root)
            self.assertEqual(result["total"], 3)
            self.assertEqual(result["files"], 2)

    def test_baseline_exists_and_is_int(self) -> None:
        import json

        data = json.loads((Path(__file__).resolve().parent.parent / "docs/architecture/print-baseline.json").read_text(encoding="utf-8"))
        self.assertIsInstance(data["total"], int)
        self.assertGreater(data["total"], 0)


if __name__ == "__main__":
    unittest.main()
