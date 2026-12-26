import json
import unittest
from pathlib import Path

from services.arbitration.transitions import TRANSITIONS


class HitlTransitionsTest(unittest.TestCase):
    def test_spec_transitions_match_code(self) -> None:
        spec = json.loads(Path("contract/hitl.spec.json").read_text(encoding="utf-8"))
        code = {(src, dst) for src, targets in TRANSITIONS.items() for dst in targets}
        self.assertEqual({(a, b) for a, b in spec["hitl_transitions"]}, code)

    def test_engine_and_tickets_share_source(self) -> None:
        from services.arbitration import engine
        from services.review import tickets

        self.assertIs(engine.TRANSITIONS, TRANSITIONS)
        self.assertIs(tickets.TRANSITIONS, TRANSITIONS)


if __name__ == "__main__":
    unittest.main()
