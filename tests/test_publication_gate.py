"""Artifact publication gate tests."""

from __future__ import annotations

import unittest

from services.artifacts.publication import publication_checks


SOURCE = {"claim_id": "c1", "scope": "formal", "status": "accepted", "claim_text": "claim text"}


class PublicationGateTests(unittest.TestCase):
    def test_formal_accepted_passes(self) -> None:
        artifact = {
            "scope": "formal",
            "state": "accepted",
            "storage_mode": "classified",
            "content_hash": "x",
            "source_claim_ids": ["c1"],
            "source_claim_hashes": {"c1": __import__("hashlib").sha256(b"claim text").hexdigest()},
        }
        checks = publication_checks(artifact, [SOURCE], payload_ok=True)
        self.assertTrue(all(checks.values()), checks)

    def test_working_or_draft_blocks(self) -> None:
        artifact = {
            "scope": "working",
            "state": "draft",
            "storage_mode": "classified",
            "content_hash": "x",
            "source_claim_ids": ["c1"],
            "source_claim_hashes": {},
        }
        checks = publication_checks(artifact, [SOURCE], payload_ok=True)
        self.assertFalse(checks["scope_formal"])
        self.assertFalse(checks["sources_frozen"])

    def test_payload_and_empty_sources_block(self) -> None:
        artifact = {
            "scope": "formal",
            "state": "accepted",
            "storage_mode": "classified",
            "content_hash": "x",
            "source_claim_ids": [],
            "source_claim_hashes": {},
        }
        checks = publication_checks(artifact, [], payload_ok=False)
        self.assertFalse(checks["payload_hash_valid"])
        self.assertFalse(checks["sources_nonempty"])


if __name__ == "__main__":
    unittest.main()
