"""Harness gate-contract coverage for Scope, Publication and HITL flows.

These tests call the production gate functions through their public service
boundaries. PostgreSQL-backed end-to-end fixtures remain the next H2 step.
"""
from __future__ import annotations

import hashlib
import unittest
from unittest import mock

from services.artifacts.publication import publication_checks
from services.claims import service as claims_service
from services.review.tickets import (
    arbitration_allows_accept,
    can_transition,
    requires_arbitration,
)

SOURCE = {
    "claim_id": "c1",
    "scope": "formal",
    "status": "accepted",
    "claim_text": "claim text",
}


class ScopeGateAcceptanceTest(unittest.TestCase):
    def test_formal_scope_requires_passing_formal_gate(self) -> None:
        with mock.patch(
            "services.claims.pg_read.get_claim",
            return_value={"claim_id": "c1"},
        ), mock.patch(
            "services.security.enforcement.require_service_authorization",
        ), mock.patch(
            "services.claims.service.formal_gate",
            return_value={"ok": False, "checks": {"has_evidence": False}},
        ), mock.patch("services.claims.pg_writes.update_claim") as update:
            with self.assertRaises(ValueError):
                claims_service.set_scope("c1", "formal", actor="alice")
            update.assert_not_called()

    def test_formal_scope_writes_only_after_gate_passes(self) -> None:
        with mock.patch(
            "services.claims.pg_read.get_claim",
            return_value={"claim_id": "c1"},
        ), mock.patch(
            "services.security.enforcement.require_service_authorization",
        ), mock.patch(
            "services.claims.service.formal_gate",
            return_value={"ok": True, "checks": {}},
        ), mock.patch("services.claims.pg_writes.update_claim") as update:
            claims_service.set_scope("c1", "formal", actor="alice")
            update.assert_called_once()


class PublicationGateAcceptanceTest(unittest.TestCase):
    def test_formal_accepted_artifact_with_frozen_sources_passes(self) -> None:
        artifact = {
            "scope": "formal",
            "state": "accepted",
            "storage_mode": "classified",
            "content_hash": "x",
            "source_claim_ids": ["c1"],
            "source_claim_hashes": {
                "c1": hashlib.sha256(b"claim text").hexdigest()
            },
        }
        checks = publication_checks(artifact, [SOURCE], payload_ok=True)
        self.assertTrue(all(checks.values()), checks)

        blocked = dict(artifact, scope="working")
        checks = publication_checks(blocked, [SOURCE], payload_ok=True)
        self.assertFalse(checks["scope_formal"])


class HitlGateAcceptanceTest(unittest.TestCase):
    def test_only_declared_transitions_are_allowed(self) -> None:
        self.assertTrue(can_transition("none", "open"))
        self.assertFalse(can_transition("pending", "open"))
        self.assertTrue(can_transition("reviewing", "accept_main"))
        self.assertFalse(can_transition("accepted_main", "accept_main"))

    def test_conflict_requires_arbitration_before_accept(self) -> None:
        self.assertTrue(requires_arbitration(1, 1, "none"))
        self.assertFalse(requires_arbitration(1, 1, "pending"))
        self.assertTrue(arbitration_allows_accept("none"))
        self.assertFalse(arbitration_allows_accept("pending"))


if __name__ == "__main__":
    unittest.main()
