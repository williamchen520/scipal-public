"""Artifact storage policy tests."""

from __future__ import annotations

import unittest

from services.artifacts.policy import retention_for_mode, validate


class ArtifactPolicyTests(unittest.TestCase):
    def test_default_mode_retention(self) -> None:
        self.assertEqual(retention_for_mode("ephemeral"), "ephemeral")
        self.assertEqual(retention_for_mode("classified"), "permanent")

    def test_ephemeral_must_stay_draft(self) -> None:
        with self.assertRaises(ValueError):
            validate("ephemeral", "accepted", "code")
        validate("ephemeral", "draft", "code")

    def test_private_and_classified_can_be_accepted(self) -> None:
        validate("private", "accepted", "assessment")
        validate("classified", "accepted", "claim")


if __name__ == "__main__":
    unittest.main()
