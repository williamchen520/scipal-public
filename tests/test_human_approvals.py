from __future__ import annotations

import os
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from services.governance.approvals import (
    approval_effective_state,
    approval_signature_status,
    ApprovalError,
    ApprovalRecord,
    ApprovalRegistry,
)


class FakeStore:
    def __init__(self):
        self.records = {}
        self.denied = []

    def save(self, record):
        self.records[record.approval_id] = record
        return record

    def get(self, approval_id):
        return self.records.get(approval_id)

    def mark_used(self, approval_id, used_at, actor):
        record = self.records[approval_id]
        updated = replace(
            record,
            used_at=used_at,
            state="used" if record.single_use else "active",
        )
        self.records[approval_id] = updated
        return updated

    def revoke(self, approval_id, actor, reason):
        record = self.records[approval_id]
        updated = replace(record, state="revoked", revocation_reason=reason)
        self.records[approval_id] = updated
        return updated

    def mark_expired(self, approval_id, actor):
        record = self.records[approval_id]
        updated = replace(record, state="expired")
        self.records[approval_id] = updated
        return updated

    def record_denied(self, approval_id, actor, reason):
        self.denied.append((approval_id, actor, reason))

    def expire_due(self, now, actor, limit=100):
        due = [
            record
            for record in self.records.values()
            if record.state == "active" and record.expires_at
            and record.expires_at <= now
        ]
        due.sort(key=lambda record: record.expires_at)
        return [self.mark_expired(record.approval_id, actor) for record in due[:limit]]


class HumanApprovalTests(unittest.TestCase):
    def _registry(self):
        return ApprovalRegistry(FakeStore())

    def _create(self, registry, **overrides):
        params = {
            "workspace_id": "ws_1",
            "actor": "human_1",
            "action": "tool.release.approve",
            "target_type": "tool_release",
            "target_id": "tool_1@1.0.0",
            "target_digest": "sha256:abc",
        }
        params.update(overrides)
        return registry.create(**params)

    def test_human_can_create_and_use_single_use_approval(self):
        registry = self._registry()
        record = self._create(registry)
        self.assertTrue(record.single_use)
        used = registry.use(
            record.approval_id,
            workspace_id="ws_1",
            action="tool.release.approve",
            target_type="tool_release",
            target_id="tool_1@1.0.0",
            target_digest="sha256:abc",
        )
        self.assertEqual(used.state, "used")
        with self.assertRaises(ApprovalError) as ctx:
            registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
            )
        self.assertEqual(ctx.exception.code, "approval_not_active")

    def test_agent_cannot_issue_approval(self):
        registry = self._registry()
        with self.assertRaises(ApprovalError) as ctx:
            self._create(registry, actor="agent")
        self.assertEqual(ctx.exception.code, "approval_human_required")

    def test_scope_is_enforced_on_use(self):
        registry = self._registry()
        record = self._create(registry, scope="release-1")
        with self.assertRaises(ApprovalError) as ctx:
            registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
                scope="release-2",
            )
        self.assertEqual(ctx.exception.code, "approval_scope_mismatch")
        used = registry.use(
            record.approval_id,
            workspace_id="ws_1",
            action="tool.release.approve",
            target_type="tool_release",
            target_id="tool_1@1.0.0",
            target_digest="sha256:abc",
            scope="release-1",
        )
        self.assertEqual(used.state, "used")

    def test_human_can_revoke_approval(self):
        registry = self._registry()
        record = self._create(registry)
        revoked = registry.revoke(record.approval_id, "human_1", "no longer needed")
        self.assertEqual(revoked.state, "revoked")
        self.assertEqual(revoked.revocation_reason, "no longer needed")
        with self.assertRaises(ApprovalError) as ctx:
            registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
            )
        self.assertEqual(ctx.exception.code, "approval_not_active")

    def test_trust_root_signature_detects_tampering(self):
        registry = self._registry()
        with mock.patch.dict(
            os.environ, {"SCIPAL_APPROVAL_TRUST_ROOT_KEY": "external-secret"},
        ):
            record = self._create(registry)
            self.assertTrue(record.signature.startswith("hmac-sha256:"))
            self.assertEqual(approval_signature_status(record), "valid")
            tampered = replace(record, target_digest="sha256:tampered")
            self.assertEqual(approval_signature_status(tampered), "invalid")
            registry.store.records[record.approval_id] = tampered
            with self.assertRaises(ApprovalError) as ctx:
                registry.use(
                    record.approval_id,
                    workspace_id="ws_1",
                    action="tool.release.approve",
                    target_type="tool_release",
                    target_id="tool_1@1.0.0",
                    target_digest="sha256:abc",
                )
        self.assertEqual(ctx.exception.code, "approval_signature_invalid")

    def test_previous_trust_root_key_accepts_old_approval(self):
        registry = self._registry()
        with mock.patch.dict(
            os.environ, {"SCIPAL_APPROVAL_TRUST_ROOT_KEY": "old-secret"},
        ):
            record = self._create(registry)
        with mock.patch.dict(
            os.environ,
            {
                "SCIPAL_APPROVAL_TRUST_ROOT_KEY": "new-secret",
                "SCIPAL_APPROVAL_TRUST_ROOT_PREVIOUS_KEYS": "old-secret",
            },
        ):
            used = registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
            )
        self.assertEqual(used.state, "used")

    def test_trust_root_key_file_is_supported(self):
        registry = self._registry()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trust-root.key"
            path.write_text("file-secret\n", encoding="utf-8")
            with mock.patch.dict(
                os.environ,
                {"SCIPAL_APPROVAL_TRUST_ROOT_KEY_FILE": str(path)},
                clear=True,
            ):
                record = self._create(registry)
                self.assertTrue(record.signature.startswith("hmac-sha256:"))
                used = registry.use(
                    record.approval_id,
                    workspace_id="ws_1",
                    action="tool.release.approve",
                    target_type="tool_release",
                    target_id="tool_1@1.0.0",
                    target_digest="sha256:abc",
                )
        self.assertEqual(used.state, "used")

    def test_expired_approval_reports_effective_state(self):
        registry = self._registry()
        record = self._create(registry)
        self.assertEqual(approval_effective_state(record), "active")
        expired = replace(
            record, expires_at="2000-01-01T00:00:00+00:00",
        )
        self.assertEqual(approval_effective_state(expired), "expired")

    def test_use_expired_approval_marks_expired(self):
        registry = self._registry()
        record = self._create(registry)
        registry.store.records[record.approval_id] = replace(
            record, expires_at="2000-01-01T00:00:00+00:00",
        )
        with self.assertRaises(ApprovalError) as ctx:
            registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
            )
        self.assertEqual(ctx.exception.code, "approval_expired")
        self.assertEqual(registry.store.records[record.approval_id].state, "expired")

    def test_failed_use_records_denied_event(self):
        registry = self._registry()
        record = self._create(registry, scope="release-1")
        with self.assertRaises(ApprovalError) as ctx:
            registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
                scope="release-2",
            )
        self.assertEqual(ctx.exception.code, "approval_scope_mismatch")
        self.assertEqual(
            registry.store.denied[-1],
            (record.approval_id, "system", "approval_scope_mismatch"),
        )

    def test_sweep_expired_marks_due_approvals(self):
        registry = self._registry()
        due = self._create(registry)
        registry.store.records[due.approval_id] = replace(
            due, expires_at="2000-01-01T00:00:00+00:00",
        )
        future = self._create(registry)
        swept = registry.sweep_expired(actor="sweeper")
        self.assertEqual([record.approval_id for record in swept], [due.approval_id])
        self.assertEqual(registry.store.records[due.approval_id].state, "expired")
        self.assertEqual(registry.store.records[future.approval_id].state, "active")

    def test_approval_is_bound_to_target_digest(self):
        registry = self._registry()
        record = self._create(registry)
        with self.assertRaises(ApprovalError) as ctx:
            registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:other",
            )
        self.assertEqual(ctx.exception.code, "approval_target_mismatch")

    def test_actor_binding_rejects_wrong_actor(self):
        registry = self._registry()
        record = self._create(registry)
        with self.assertRaises(ApprovalError) as ctx:
            registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
                actor="human_2",
                actor_id="human_2",
                require_actor=True,
            )
        self.assertEqual(ctx.exception.code, "approval_actor_mismatch")
        used = registry.use(
            record.approval_id,
            workspace_id="ws_1",
            action="tool.release.approve",
            target_type="tool_release",
            target_id="tool_1@1.0.0",
            target_digest="sha256:abc",
            actor="human_1",
            actor_id="human_1",
            require_actor=True,
        )
        self.assertEqual(used.state, "used")

    def test_nonce_binding_rejects_wrong_or_missing_nonce(self):
        registry = self._registry()
        record = self._create(registry)
        with self.assertRaises(ApprovalError) as ctx:
            registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
                nonce="wrong",
                require_nonce=True,
            )
        self.assertEqual(ctx.exception.code, "approval_nonce_mismatch")
        with self.assertRaises(ApprovalError) as ctx:
            registry.use(
                record.approval_id,
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
                require_nonce=True,
            )
        self.assertEqual(ctx.exception.code, "approval_nonce_required")
        used = registry.use(
            record.approval_id,
            workspace_id="ws_1",
            action="tool.release.approve",
            target_type="tool_release",
            target_id="tool_1@1.0.0",
            target_digest="sha256:abc",
            nonce=record.nonce,
            require_nonce=True,
        )
        self.assertEqual(used.state, "used")

    def test_expired_approval_is_rejected(self):
        record = ApprovalRecord(
            approval_id="appr_1",
            workspace_id="ws_1",
            actor_id="human_1",
            action="tool.release.approve",
            target_type="tool_release",
            target_id="tool_1@1.0.0",
            target_digest="sha256:abc",
            expires_at=datetime(2000, 1, 1, tzinfo=timezone.utc).isoformat(),
        )
        with self.assertRaises(ApprovalError) as ctx:
            record.validate_use(
                workspace_id="ws_1",
                action="tool.release.approve",
                target_type="tool_release",
                target_id="tool_1@1.0.0",
                target_digest="sha256:abc",
            )
        self.assertEqual(ctx.exception.code, "approval_expired")


if __name__ == "__main__":
    unittest.main()
