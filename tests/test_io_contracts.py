"""C-01 I/O contract tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_io_contracts import validate

ROOT = Path(__file__).resolve().parent.parent


class IoContractTests(unittest.TestCase):
    def test_repo_contracts_are_valid(self) -> None:
        self.assertEqual(validate(ROOT), [])

    def test_unknown_route_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "contract/io").mkdir(parents=True)
            (root / "docs/architecture/generated").mkdir(parents=True)
            (root / "docs/architecture/generated/route-flow.json").write_text(
                json.dumps({"routes": []}), encoding="utf-8"
            )
            (root / "contract/io/x.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id": "x",
                        "producer": "p",
                        "endpoint": {"method": "GET", "rule": "/missing"},
                        "required_response": ["a"],
                        "consumers": ["c"],
                    }
                ),
                encoding="utf-8",
            )
            self.assertTrue(any("route not found" in e for e in validate(root)))


if __name__ == "__main__":
    unittest.main()
