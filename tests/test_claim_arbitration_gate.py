"""Formal gate arbitration tests."""

from __future__ import annotations

import unittest

from services.review.tickets import arbitration_allows_accept


class ArbitrationGateTests(unittest.TestCase):
    def test_unresolved_blocks(self) -> None:
        for state in ("pending", "reviewing", "disputed"):
            self.assertFalse(arbitration_allows_accept(state))

    def test_resolved_or_absent_allows(self) -> None:
        for state in ("none", "accepted_main", "accepted_side", "rejected_rerun"):
            self.assertTrue(arbitration_allows_accept(state))


if __name__ == "__main__":
    unittest.main()
