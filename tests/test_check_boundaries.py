"""Boundary map checker tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_boundaries import check_map

ROOT = Path(__file__).resolve().parent.parent


class BoundaryCheckTests(unittest.TestCase):
    def test_forbidden_import_is_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.py"
            path.write_text("import forbidden_pkg\n", encoding="utf-8")
            findings = check_map(
                {
                    "checks": [
                        {
                            "id": "no-sqlite",
                            "severity": "error",
                            "paths": [str(path)],
                            "forbidden_imports": ["forbidden_pkg"],
                        }
                    ]
                }
            )
        self.assertTrue(any(item["severity"] == "error" for item in findings))

    def test_allowed_exception_is_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "code.py"
            path.write_text("import psycopg\n", encoding="utf-8")
            findings = check_map(
                {
                    "checks": [
                        {
                            "id": "no-pg",
                            "severity": "error",
                            "paths": [str(path)],
                            "forbidden_imports": ["psycopg"],
                            "allowed": [str(path).replace("\\", "/")],
                            "reason": "read-only",
                        }
                    ]
                }
            )
        self.assertTrue(any(item["severity"] == "warning" for item in findings))

    def test_repo_boundary_map_has_no_stale_findings(self) -> None:
        data = json.loads(
            (ROOT / "docs" / "architecture" / "boundary-map.json").read_text(encoding="utf-8")
        )
        self.assertEqual(check_map(data), [])


if __name__ == "__main__":
    unittest.main()
