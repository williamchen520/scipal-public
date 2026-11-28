"""DSH scheduler MCP helper tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp_server"))

from scheduler_server import _parse_input  # noqa: E402


class SchedulerMcpTests(unittest.TestCase):
    def test_parse_empty(self) -> None:
        self.assertEqual(_parse_input(""), {})

    def test_parse_object(self) -> None:
        self.assertEqual(_parse_input('{"paper_id":"p1"}'), {"paper_id": "p1"})

    def test_reject_array(self) -> None:
        with self.assertRaises(ValueError):
            _parse_input("[]")


if __name__ == "__main__":
    unittest.main()
