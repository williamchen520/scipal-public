"""Principal and default auth policy (W1 1A)."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask

from services.security.principal import (
    Principal,
    PrincipalRequired,
    actor_for_write,
    bind_principal,
    current,
    from_api_token,
    policy_principal,
    require_principal,
    set_current,
)
from services.tenancy.web import auth_required, resolve_workspace


class PrincipalTest(unittest.TestCase):
    def test_auth_required_default_true(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SCIPAL_AUTH_REQUIRED", None)
            self.assertTrue(auth_required())
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}, clear=False):
            self.assertFalse(auth_required())

    def test_from_string_token(self):
        p = from_api_token("alice")
        self.assertIsNotNone(p)
        self.assertEqual(p.user_id, "alice")
        self.assertEqual(p.owner, "alice")

    def test_from_mapping_token(self):
        p = from_api_token({"user_id": "bob", "workspace_id": "ws2", "roles": ["pi"]})
        self.assertEqual(p.workspace_id, "ws2")
        self.assertEqual(p.roles, ("pi",))

    def test_resolve_workspace_uses_principal(self):
        app = Flask(__name__)
        with app.test_request_context("/api/x"):
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))
            self.assertEqual(resolve_workspace(db_path="unused"), "ws1")

    def test_no_principal_and_auth_required_returns_none(self):
        app = Flask(__name__)
        with app.test_request_context("/api/x"):
            with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False):
                self.assertIsNone(resolve_workspace(db_path="unused"))

    def test_bind_principal_propagates_non_flask_context(self):
        user = Principal(user_id="alice", workspace_id="ws1", roles=("owner",))
        with bind_principal(user):
            self.assertIs(current(), user)
            self.assertEqual(require_principal().user_id, "alice")
        self.assertIsNone(current())

    def test_require_principal_rejects_anonymous(self):
        with self.assertRaises(PrincipalRequired):
            require_principal()

    def test_actor_for_write_only_falls_back_when_auth_disabled(self):
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}, clear=False):
            with self.assertRaises(PrincipalRequired):
                actor_for_write("human")
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}, clear=False):
            self.assertEqual(actor_for_write("human"), "human")

    def test_policy_principal_maps_workspace_role(self):
        user = Principal(user_id="alice", workspace_id="ws1", roles=("owner",))
        mapped = policy_principal(user)
        self.assertEqual(mapped.user_id, "alice")
        self.assertEqual(mapped.memberships["ws1"], "tenant_owner")


if __name__ == "__main__":
    unittest.main()
