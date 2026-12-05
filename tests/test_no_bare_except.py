"""5A-3: production code must not use bare except."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class NoBareExceptTests(unittest.TestCase):
    def test_no_bare_except_in_production(self) -> None:
        files: list[Path] = []
        for name in ("services", "routes", "mcp_server"):
            path = ROOT / name
            if path.exists():
                files.extend(path.rglob("*.py"))
        files.extend(ROOT.glob("*.py"))
        found = []
        for path in files:
            try:
                tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ExceptHandler) and node.type is None:
                    found.append(f"{path.relative_to(ROOT)}:{node.lineno}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
