"""H4: non-idempotent INSERT baseline guard."""

from __future__ import annotations

import unittest
from pathlib import Path

from scripts.check_insert_idempotency import check

ROOT = Path(__file__).resolve().parent.parent


class InsertIdempotencyTests(unittest.TestCase):
    def test_no_new_non_idempotent_insert(self) -> None:
        self.assertEqual(check(), [])

    def test_baseline_exists(self) -> None:
        self.assertTrue((ROOT / "docs/architecture/insert-idempotency-baseline.json").exists())


if __name__ == "__main__":
    unittest.main()
