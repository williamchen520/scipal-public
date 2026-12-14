"""DOC-01: setting formal must pass the formal gate; working does not."""
from __future__ import annotations

import unittest
from unittest import mock

from services.claims import service as claims_service


class ClaimScopeGateTest(unittest.TestCase):
    def test_formal_rejected_when_gate_fails(self):
        with mock.patch("services.claims.pg_read.get_claim", return_value={"claim_id": "c1"}), \
             mock.patch("services.claims.service.formal_gate", return_value={"ok": False, "checks": {"has_evidence": False}}), \
             mock.patch("services.claims.pg_writes.update_claim") as update:
            with self.assertRaises(ValueError):
                claims_service.set_scope("c1", "formal", actor="alice")
            update.assert_not_called()

    def test_formal_accepted_when_gate_passes(self):
        with mock.patch("services.claims.pg_read.get_claim", return_value={"claim_id": "c1"}), \
             mock.patch("services.claims.service.formal_gate", return_value={"ok": True, "checks": {}}), \
             mock.patch("services.claims.pg_writes.update_claim") as update:
            claims_service.set_scope("c1", "formal", actor="alice")
            update.assert_called_once()

    def test_working_does_not_call_gate(self):
        with mock.patch("services.claims.pg_read.get_claim", return_value={"claim_id": "c1"}), \
             mock.patch("services.claims.service.formal_gate") as gate, \
             mock.patch("services.claims.pg_writes.update_claim"):
            claims_service.set_scope("c1", "working", actor="alice")
            gate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
