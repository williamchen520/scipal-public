"""Codegraph rebuild reminder tests."""

from __future__ import annotations

import unittest

from scripts.remind_code_graph import needs_rebuild


class ReminderTests(unittest.TestCase):
    def test_core_and_tracing_paths_trigger(self) -> None:
        hits = needs_rebuild([
            "services/imports/session.py",
            "services/observability/tracing.py",
            "mcp_server/paper_server.py",
            "docs/readme.md",
        ])
        self.assertIn("services/imports/session.py", hits)
        self.assertIn("services/observability/tracing.py", hits)
        self.assertIn("mcp_server/paper_server.py", hits)
        self.assertNotIn("docs/readme.md", hits)

    def test_non_core_paths_do_not_trigger(self) -> None:
        self.assertEqual(needs_rebuild(["docs/readme.md", "tests/test_x.py"]), [])


if __name__ == "__main__":
    unittest.main()
