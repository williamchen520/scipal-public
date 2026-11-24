"""H5 auto-open policy tests."""

from __future__ import annotations

import unittest

from services.review.tickets import requires_arbitration


class H5AutoOpenTests(unittest.TestCase):
    def test_conflict_opens_only_once(self) -> None:
        self.assertTrue(requires_arbitration(2, 1, "none"))
        self.assertFalse(requires_arbitration(2, 1, "pending"))

    def test_no_conflict_does_not_open(self) -> None:
        self.assertFalse(requires_arbitration(3, 0, "none"))
        self.assertFalse(requires_arbitration(0, 2, "none"))


if __name__ == "__main__":
    unittest.main()
