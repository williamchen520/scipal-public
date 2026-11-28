"""Boundary map checker tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.check_boundaries import check_map


class BoundaryCheckTests(unittest.TestCase):
    def test_forbidden_import_is_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.py"
            path.write_text("import sqlite3\n", encoding="utf-8")
            findings = check_map(
                {
                    "checks": [
                        {
                            "id": "no-sqlite",
                            "severity": "error",
                            "paths": [str(path)],
                            "forbidden_imports": ["sqlite3"],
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


if __name__ == "__main__":
    unittest.main()
