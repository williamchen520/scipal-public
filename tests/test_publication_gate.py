"""Artifact publication gate tests."""

from __future__ import annotations

import unittest

from services.artifacts.publication import publication_checks


class PublicationGateTests(unittest.TestCase):
    def test_formal_accepted_passes(self) -> None:
        checks = publication_checks(
            {"scope": "formal", "state": "accepted", "storage_mode": "classified", "content_hash": "x"},
            ["formal"],
        )
        self.assertTrue(all(checks.values()))

    def test_working_or_draft_blocks(self) -> None:
        checks = publication_checks(
            {"scope": "working", "state": "draft", "storage_mode": "classified", "content_hash": "x"},
            ["working"],
        )
        self.assertFalse(all(checks.values()))

    def test_ephemeral_blocks(self) -> None:
        checks = publication_checks(
            {"scope": "formal", "state": "accepted", "storage_mode": "ephemeral", "content_hash": "x"},
            [],
        )
        self.assertFalse(checks["not_ephemeral"])


if __name__ == "__main__":
    unittest.main()
