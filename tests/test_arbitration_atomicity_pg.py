"""LOG-07: arbitration state and audit are atomic (requires PG)."""

from __future__ import annotations

import os
import unittest
from tests.support.env_gate import env_gated
import uuid
from unittest import mock

from services.arbitration.service import ArbitrationService


def _pg_configured() -> bool:
    return bool(os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN"))


@env_gated(_pg_configured(), "PostgreSQL DSN not configured")
class ArbitrationAtomicityPGTests(unittest.TestCase):
    def setUp(self) -> None:
        self.claim_id = f"claim_tx_{uuid.uuid4().hex[:12]}"
        self.service = ArbitrationService()

    def test_event_failure_rolls_back_state(self) -> None:
        self.service.ensure_claim_case(self.claim_id, ())
        with mock.patch(
            "services.arbitration.store.append_audit",
            side_effect=RuntimeError("audit down"),
        ):
            with self.assertRaises(RuntimeError):
                self.service.transition_claim(self.claim_id, "reviewing", actor="human")
        self.assertEqual(self.service.state(self.claim_id), "pending")

    def test_event_failure_rolls_back_new_case(self) -> None:
        with mock.patch(
            "services.arbitration.store.append_audit",
            side_effect=RuntimeError("audit down"),
        ):
            with self.assertRaises(RuntimeError):
                self.service.ensure_claim_case(self.claim_id, ())
        self.assertIsNone(self.service.latest_case(self.claim_id))


if __name__ == "__main__":
    unittest.main()
