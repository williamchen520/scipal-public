"""5B: container log limits and access-log redaction."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class LogRetentionConfigTests(unittest.TestCase):
    def test_compose_has_log_limits(self) -> None:
        text = (ROOT / "deploy/docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn("max-size:", text)
        self.assertIn("max-file:", text)
        self.assertGreaterEqual(text.count("logging: *default-logging"), 6)

    def test_access_log_drops_query_string(self) -> None:
        text = (ROOT / "deploy/entrypoint.sh").read_text(encoding="utf-8")
        self.assertIn("--access-logformat", text)
        self.assertIn("%(m)s %(U)s", text)
        self.assertNotIn("%(q)s", text)


if __name__ == "__main__":
    unittest.main()
