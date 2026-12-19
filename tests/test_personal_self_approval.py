"""P1.1 Personal self-approval marker/audit tests."""

from __future__ import annotations

import unittest

from services.governance.personal_approval import (
    PersonalSelfApproval,
    actor_is_human,
    is_self_approvable,
    self_approval_event,
)
from services.scheduler.hitl import validate_personal_self_approval


class PersonalSelfApprovalTest(unittest.TestCase):
    def test_owner_can_self_approve_human_decision_only(self):
        self.assertTrue(validate_personal_self_approval("approve", "owner", "owner", True))
        self.assertTrue(actor_is_human("owner"))
        self.assertTrue(is_self_approvable("agent_task.approve"))
        self.assertTrue(is_self_approvable("code.derivation.freeze"))
        self.assertTrue(is_self_approvable("tool.release.approve"))
        self.assertTrue(is_self_approvable("tool.release.retire"))
        self.assertFalse(is_self_approvable("unknown.action"))

    def test_agent_cannot_self_approve(self):
        self.assertFalse(actor_is_human("agent"))
        self.assertFalse(actor_is_human("plugin:claim-verifier"))
        with self.assertRaises(ValueError):
            validate_personal_self_approval("approve", "agent", "agent", True)
        with self.assertRaises(ValueError):
            self_approval_event(actor="agent", action="agent_task.approve", target="t1")

    def test_event_contains_explicit_marker_and_audit_fields(self):
        event = self_approval_event(
            actor="owner", action="agent_task.approve", target="task_1",
            workspace_id="ws_1", task_id="task_1", run_id="run_1",
            correlation_id="corr_1", decision_id="dec_1",
        )
        metadata = event.metadata
        self.assertTrue(metadata["personal_self_approval"])
        self.assertEqual(metadata["self_approval_scope"], "personal_owner")
        self.assertEqual(metadata["self_approval_action"], "agent_task.approve")
        self.assertEqual(metadata["self_approval_actor"], "owner")
        self.assertEqual(metadata["decision_id"], "dec_1")
        self.assertEqual(event.correlation_id, "corr_1")
        self.assertEqual(event.plugin_id, "")
        tool_event = self_approval_event(
            actor="owner", action="tool.release.approve", target="tool_1",
        )
        self.assertTrue(tool_event.metadata["personal_self_approval"])

    def test_metadata_helper(self):
        marker = PersonalSelfApproval(
            actor="owner", action="agent_task.approve", target="task_1",
            task_id="task_1", decision_id="dec_1",
        )
        self.assertTrue(marker.audit_metadata()["personal_self_approval"])


if __name__ == "__main__":
    unittest.main()
