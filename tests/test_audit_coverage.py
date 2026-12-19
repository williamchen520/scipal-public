from __future__ import annotations

import unittest

from scripts.check_audit_coverage import (
    CODE_CAPABILITY_REQUIRED_ACTIONS,
    resolve_required_actions,
)


class AuditCoverageGateTest(unittest.TestCase):
    def test_code_capability_profile_requires_key_actions(self):
        required = resolve_required_actions("", code_capability=True)
        self.assertIn("code.proposal.created", required)
        self.assertIn("code.derivation.frozen", required)
        self.assertIn("tool.release.approved", required)
        self.assertIn("human.approval.issued", required)
        self.assertIn("bio_code_author.completed", required)
        self.assertEqual(required, sorted(required))

    def test_explicit_actions_are_merged_and_trimmed(self):
        required = resolve_required_actions(
            " custom.action , code.proposal.created ",
            code_capability=False,
        )
        self.assertEqual(required, ["code.proposal.created", "custom.action"])
        self.assertIn("code.derivation.frozen", CODE_CAPABILITY_REQUIRED_ACTIONS)


if __name__ == "__main__":
    unittest.main()
