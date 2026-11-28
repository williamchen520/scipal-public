"""S3 ticket state tests."""

from __future__ import annotations

import unittest

from services.review.tickets import can_transition, state_from_events, transition


class TicketStateTests(unittest.TestCase):
    def test_state_from_events(self) -> None:
        events = [
            {"action": "ticket:open"},
            {"action": "ticket:reviewing"},
            {"action": "ticket:accept_main"},
        ]
        self.assertEqual(state_from_events(events), "accepted_main")

    def test_legacy_write_is_disabled(self) -> None:
        with self.assertRaises(RuntimeError):
            transition("c1", "open", actor="human", apply=True)

    def test_invalid_transition(self) -> None:
        self.assertFalse(can_transition("none", "accept_main"))
        self.assertTrue(can_transition("pending", "reviewing"))
        self.assertTrue(can_transition("reviewing", "disputed"))
        self.assertFalse(can_transition("accepted_main", "accept_side"))


if __name__ == "__main__":
    unittest.main()
