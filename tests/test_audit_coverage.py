from __future__ import annotations

import unittest

from scripts.check_audit_coverage import (
    CODE_CAPABILITY_REQUIRED_ACTIONS,
    RUNTIME_GOVERNANCE_REQUIRED_ACTIONS,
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

    def test_runtime_governance_profile_requires_key_actions(self):
        required = resolve_required_actions("", runtime_governance=True)
        self.assertIn("tool.release.gate_evaluated", required)
        self.assertIn("code.parameter_memory.recorded", required)
        self.assertIn("bio.step.approved", required)
        self.assertIn("bio.checkpoint.created", required)
        self.assertIn("bio.run.parameter_stale_warning", required)
        self.assertIn("human.approval.revoked", required)
        self.assertIn("human.approval.issued", required)
        self.assertIn("human.approval.used", required)
        self.assertIn("human.approval.expired", required)
        self.assertIn("human.approval.denied", required)
        self.assertIn("code.parameter_memory.expired", required)
        self.assertIn("bio.checkpoint.created", RUNTIME_GOVERNANCE_REQUIRED_ACTIONS)
        self.assertEqual(required, sorted(required))


if __name__ == "__main__":
    unittest.main()
