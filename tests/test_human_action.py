"""Human confirmation guard tests."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden, ServiceUnavailable

from services.security.human_action import HEADER, TOKEN_ENV, require_human_action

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


if __name__ == "__main__":
    unittest.main()
