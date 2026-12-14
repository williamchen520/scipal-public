"""Claim object ownership (W1 1B)."""
from __future__ import annotations

import unittest

from flask import Flask

from routes.claims import build_claims_blueprint
from services.security.principal import Principal, set_current


class FakeService:
    def ensure_schema(self, db_path):
        return None

    def get_claim(self, conn, claim_id):
        return {"claim_id": claim_id, "workspace_id": "ws2", "owner_id": "bob"}


class ClaimOwnershipTest(unittest.TestCase):
    def test_other_workspace_is_404(self):
        app = Flask(__name__)
        app.register_blueprint(
            build_claims_blueprint(db_path="unused", service=FakeService())
        )

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        client = app.test_client()
        self.assertEqual(client.get("/api/claims/c1").status_code, 404)


if __name__ == "__main__":
    unittest.main()
