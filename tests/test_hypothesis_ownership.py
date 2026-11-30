"""Hypothesis ownership and server-injected identity (W1 1C)."""
from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.hypotheses import build_hypotheses_blueprint
from services.security.principal import Principal, set_current


class HypothesisOwnershipTest(unittest.TestCase):
    def test_other_workspace_is_404(self):
        app = Flask(__name__)
        app.register_blueprint(build_hypotheses_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        client = app.test_client()
        with mock.patch(
            "routes.hypotheses.registry.get_hypothesis",
            return_value={"workspace_id": "ws2", "owner_id": "bob"},
        ):
            self.assertEqual(client.get("/api/hypotheses/h1").status_code, 404)


if __name__ == "__main__":
    unittest.main()
