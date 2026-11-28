"""Pure tests for arbitration dual-read mapping (Phase B)."""
from __future__ import annotations

import unittest

from services.arbitration.adapters.claims import state_from_events


class DualReadMappingTest(unittest.TestCase):
    def test_no_ticket_is_none(self):
        self.assertEqual(state_from_events([]), "none")

    def test_last_ticket_action_wins(self):
        events = [
            {"action": "ticket:open"},
            {"action": "ticket:reviewing"},
            {"action": "ticket:accept_main"},
        ]
        self.assertEqual(state_from_events(events), "accepted_main")

    def test_non_ticket_events_are_ignored(self):
        events = [{"action": "status:accepted"}, {"action": "ticket:disputed"}]
        self.assertEqual(state_from_events(events), "disputed")


if __name__ == "__main__":
    unittest.main()
