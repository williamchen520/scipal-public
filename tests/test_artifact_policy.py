"""Artifact storage policy tests."""

from __future__ import annotations

import unittest

from services.artifacts.policy import retention_for_mode, validate, validate_scope
from services.artifacts.store import sha256


class ArtifactPolicyTests(unittest.TestCase):
    def test_default_mode_retention(self) -> None:
        self.assertEqual(retention_for_mode("ephemeral"), "ephemeral")
        self.assertEqual(retention_for_mode("classified"), "permanent")

    def test_ephemeral_must_stay_draft(self) -> None:
        with self.assertRaises(ValueError):
            validate("ephemeral", "accepted", "code")
        validate("ephemeral", "draft", "code")

    def test_scope_values(self) -> None:
        validate_scope("working")
        validate_scope("formal")
        with self.assertRaises(ValueError):
            validate_scope("public")

    def test_payload_hash(self) -> None:
        self.assertEqual(sha256(b"x"), sha256(b"x"))

    def test_private_and_classified_can_be_accepted(self) -> None:
        validate("private", "accepted", "assessment")
        validate("classified", "accepted", "claim")


if __name__ == "__main__":
    unittest.main()
