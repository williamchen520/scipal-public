"""H2 candidate transition guard tests."""

from __future__ import annotations

import unittest

from services.hypothesis.candidates import ALLOWED_REVIEW


class CandidateTransitionTests(unittest.TestCase):
    def test_proposed_can_review(self) -> None:
        self.assertEqual(ALLOWED_REVIEW["proposed"], {"accepted", "rejected", "deferred"})

    def test_accepted_is_terminal(self) -> None:
        self.assertEqual(ALLOWED_REVIEW["accepted"], set())

    def test_deferred_cannot_reopen_via_review(self) -> None:
        self.assertNotIn("proposed", ALLOWED_REVIEW["deferred"])


if __name__ == "__main__":
    unittest.main()
