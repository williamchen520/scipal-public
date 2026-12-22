"""Desktop update manifest tests."""
from __future__ import annotations

import unittest

from scripts.check_desktop_update import evaluate_update


class DesktopUpdateCheckTests(unittest.TestCase):
    def test_newer_signed_manifest_is_allowed(self):
        result = evaluate_update(
            "0.1.0",
            {"version": "0.2.0", "channel": "stable", "signed": True},
        )
        self.assertTrue(result["update_available"])
        self.assertTrue(result["allowed"])
        self.assertEqual(result["reason"], "allowed")

    def test_unsigned_target_is_blocked_by_default(self):
        result = evaluate_update(
            "0.1.0",
            {"version": "0.2.0", "channel": "stable", "signed": False},
        )
        self.assertTrue(result["update_available"])
        self.assertFalse(result["allowed"])
        self.assertEqual(result["reason"], "target_not_signed")

    def test_channel_and_version_gates(self):
        channel = evaluate_update(
            "0.1.0",
            {"version": "0.2.0", "channel": "beta", "signed": True},
            channel="stable",
        )
        self.assertFalse(channel["allowed"])
        same = evaluate_update(
            "0.1.0",
            {"version": "0.1.0", "channel": "stable", "signed": True},
        )
        self.assertFalse(same["update_available"])
        self.assertEqual(same["reason"], "not_newer")


if __name__ == "__main__":
    unittest.main()
