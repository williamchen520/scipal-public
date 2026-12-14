"""Arbitration object ownership (W1 1B)."""
from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.arbitration import build_arbitration_blueprint
from services.security.principal import Principal, set_current


class ArbitrationOwnershipTest(unittest.TestCase):
    def test_other_workspace_ticket_is_404(self):
        app = Flask(__name__)
        app.register_blueprint(build_arbitration_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        client = app.test_client()
        with mock.patch(
            "routes.arbitration.pg_read.get_claim",
            return_value={"claim_id": "c1", "workspace_id": "ws2"},
        ):
            self.assertEqual(client.get("/api/arbitration/tickets/c1").status_code, 404)


if __name__ == "__main__":
    unittest.main()
