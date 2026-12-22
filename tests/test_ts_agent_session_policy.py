"""TS Agent session policy tests."""
from __future__ import annotations

import unittest

from services.agents.ts_agent_session_policy import (
    SessionPolicyError,
    authorize_extension,
    redact_session_payload,
    session_retention_hours,
)


class TsAgentSessionPolicyTests(unittest.TestCase):
    def test_session_retention_tiers_and_raw_denied(self):
        self.assertEqual(session_retention_hours("public"), 30 * 24)
        self.assertEqual(session_retention_hours("schema_only"), 7 * 24)
        self.assertEqual(session_retention_hours("approved_data"), 24)
        self.assertEqual(session_retention_hours("unknown"), 7 * 24)
        with self.assertRaises(SessionPolicyError):
            session_retention_hours("raw")

    def test_redaction_removes_raw_and_secret_keys_recursively(self):
        payload = {
            "messages": [{"text": "safe", "raw": "drop", "secret": "drop"}],
            "token": "drop",
            "nested": {"rows": [1, 2], "label": "keep"},
        }
        redacted = redact_session_payload(payload)
        self.assertEqual(redacted["messages"][0]["text"], "safe")
        self.assertNotIn("raw", redacted["messages"][0])
        self.assertNotIn("secret", redacted["messages"][0])
        self.assertNotIn("token", redacted)
        self.assertEqual(redacted["nested"], {"label": "keep"})

    def test_extension_allowlist_and_version_pin(self):
        default_denied = authorize_extension("scipal-code", "1.0.0", first_party=True)
        self.assertFalse(default_denied["allowed"])
        third_party = authorize_extension(
            "third-party", "1.0.0", first_party=False,
            allowlist={"third-party": ("1.0.0",)},
        )
        self.assertFalse(third_party["allowed"])
        allowed = authorize_extension(
            "scipal-code", "1.0.0", first_party=True,
            allowlist={"scipal-code": ("1.0.0",)},
        )
        self.assertTrue(allowed["allowed"])
        wrong_version = authorize_extension(
            "scipal-code", "2.0.0", first_party=True,
            allowlist={"scipal-code": ("1.0.0",)},
        )
        self.assertFalse(wrong_version["allowed"])
        self.assertEqual(wrong_version["reason"], "extension_version_not_allowlisted")


if __name__ == "__main__":
    unittest.main()
