"""5A-2i: ruff T20 config tests."""

from __future__ import annotations

import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class RuffPrintConfigTests(unittest.TestCase):
    def test_t20_selected(self) -> None:
        data = tomllib.loads((ROOT / "ruff.toml").read_text(encoding="utf-8"))
        self.assertIn("T20", data["lint"]["select"])

    def test_cli_and_demo_files_are_ignored(self) -> None:
        data = tomllib.loads((ROOT / "ruff.toml").read_text(encoding="utf-8"))
        ignored = data["lint"]["per-file-ignores"]
        for path in (
            "services/workflow/run.py",
            "services/domain_packs/cli.py",
            "mcp_server/selftest.py",
        ):
            self.assertEqual(ignored[path], ["T20"])

    def test_new_file_is_not_ignored(self) -> None:
        data = tomllib.loads((ROOT / "ruff.toml").read_text(encoding="utf-8"))
        self.assertNotIn("services/new_module.py", data["lint"]["per-file-ignores"])


if __name__ == "__main__":
    unittest.main()
