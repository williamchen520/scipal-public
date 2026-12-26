"""Human confirmation guard tests."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden, ServiceUnavailable

from services.security.human_action import (
    APPROVAL_HEADER,
    APPROVAL_NONCE_HEADER,
    HEADER,
    TOKEN_ENV,
    require_human_action,
    require_human_approval,
)
from services.security.principal import Principal, bind_principal

app = Flask(__name__)


class HumanActionTests(unittest.TestCase):
    def test_missing_configuration_fails_closed(self) -> None:
        with mock.patch.dict(os.environ, {TOKEN_ENV: ""}, clear=False), mock.patch(
            "services.security.human_action._audit_denial"
        ) as audit:
            with app.test_request_context(headers={HEADER: "x"}):
                with self.assertRaises(ServiceUnavailable):
                    require_human_action()
        audit.assert_called_once_with("human_action_token_not_configured")

    def test_wrong_or_missing_token_is_forbidden(self) -> None:
        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}, clear=False), mock.patch(
            "services.security.human_action._audit_denial"
        ) as audit:
            with app.test_request_context(headers={HEADER: "wrong"}):
                with self.assertRaises(Forbidden):
                    require_human_action()
            with app.test_request_context(headers={}):
                with self.assertRaises(Forbidden):
                    require_human_action()
        self.assertEqual(audit.call_count, 2)

    def test_correct_token_passes(self) -> None:
        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}, clear=False):
            with app.test_request_context(headers={HEADER: "secret"}):
                require_human_action()

    def test_denied_audit_writes_security_event(self) -> None:
        from services.security import human_action

        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}, clear=False), \
             mock.patch("services.db.pg_pool.core_connection") as connection, \
             mock.patch("services.governance.audit.append_audit") as append, \
             mock.patch("services.governance.audit.new_event") as new_event, \
             app.test_request_context("/api/hypotheses/h1/actions", method="POST"):
            human_action._audit_denial("human_action_required")
        pg = connection.return_value.__enter__.return_value
        self.assertTrue(append.called)
        self.assertTrue(pg.commit.called)
        event = new_event.call_args.kwargs
        self.assertEqual(event["aggregate_type"], "security")
        self.assertEqual(event["action"], "human_action_denied")
        self.assertEqual(event["result"], "denied")

    def test_bound_approval_checks_actor_target_nonce_and_replay(self) -> None:
        from services.governance.approvals import ApprovalRegistry
        from tests.test_human_approvals import FakeStore

        registry = ApprovalRegistry(FakeStore())
        record = registry.create(
            "ws_1", "alice", "claim.promote",
            target_type="claim",
            target_id="claim_1",
            target_digest="sha256:abc",
        )
        headers = {
            APPROVAL_HEADER: record.approval_id,
            APPROVAL_NONCE_HEADER: record.nonce,
        }
        with mock.patch("services.security.human_action._audit_denial"):
            with app.test_request_context("/api/claims/c1/promote", method="POST", headers=headers):
                with bind_principal(Principal(user_id="alice", workspace_id="ws_1", kind="user")):
                    used = require_human_approval(
                        action="claim.promote",
                        target_type="claim",
                        target_id="claim_1",
                        target_digest="sha256:abc",
                        approvals=registry,
                    )
            self.assertEqual(used.state, "used")
            with app.test_request_context("/api/claims/c1/promote", method="POST", headers=headers):
                with bind_principal(Principal(user_id="alice", workspace_id="ws_1", kind="user")):
                    with self.assertRaises(Forbidden):
                        require_human_approval(
                            action="claim.promote",
                            target_type="claim",
                            target_id="claim_1",
                            target_digest="sha256:abc",
                            approvals=registry,
                        )

    def test_bound_approval_rejects_wrong_actor_and_target(self) -> None:
        from services.governance.approvals import ApprovalRegistry
        from tests.test_human_approvals import FakeStore

        registry = ApprovalRegistry(FakeStore())
        record = registry.create(
            "ws_1", "alice", "claim.promote",
            target_type="claim",
            target_id="claim_1",
            target_digest="sha256:abc",
        )
        headers = {
            APPROVAL_HEADER: record.approval_id,
            APPROVAL_NONCE_HEADER: record.nonce,
        }
        with mock.patch("services.security.human_action._audit_denial"):
            with app.test_request_context("/api/claims/c1/promote", method="POST", headers=headers):
                with bind_principal(Principal(user_id="bob", workspace_id="ws_1", kind="user")):
                    with self.assertRaises(Forbidden):
                        require_human_approval(
                            action="claim.promote",
                            target_type="claim",
                            target_id="claim_1",
                            target_digest="sha256:abc",
                            approvals=registry,
                        )
            with app.test_request_context("/api/claims/c1/promote", method="POST", headers=headers):
                with bind_principal(Principal(user_id="alice", workspace_id="ws_1", kind="user")):
                    with self.assertRaises(Forbidden):
                        require_human_approval(
                            action="claim.promote",
                            target_type="claim",
                            target_id="claim_1",
                            target_digest="sha256:other",
                            approvals=registry,
                        )

    def test_bound_approval_local_mode_without_principal_is_noop(self) -> None:
        with mock.patch.dict(
            os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}, clear=False,
        ), app.test_request_context("/api/artifacts/a1/promote", method="POST"):
            self.assertIsNone(require_human_approval(
                action="artifact.promote",
                target_type="artifact",
                target_id="a1",
                target_digest="sha256:abc",
            ))


if __name__ == "__main__":
    unittest.main()
