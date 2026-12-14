"""RAG control principal policy (W1 1C)."""
from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.rag_control import build_rag_control_blueprint
from services.security.principal import Principal, set_current


class RagAccessTest(unittest.TestCase):
    def _client(self, principal):
        app = Flask(__name__)
        app.register_blueprint(build_rag_control_blueprint())

        @app.before_request
        def _principal():
            set_current(principal)

        return app.test_client()

    def test_worker_cannot_read_providers(self):
        client = self._client(Principal(user_id="w", kind="worker", workspace_id="ws1", owner="w"))
        self.assertEqual(client.get("/api/rag/providers").status_code, 401)

    def test_agent_cannot_dispatch(self):
        client = self._client(Principal(user_id="a", kind="agent", workspace_id="ws1", owner="a"))
        self.assertEqual(client.post("/api/rag/plans/p1/dispatch").status_code, 403)

    def test_multi_other_workspace_is_404(self):
        client = self._client(Principal(user_id="u", kind="user", workspace_id="ws1", owner="u"))
        with mock.patch(
            "routes.rag_control.get_multi",
            return_value={"multi_run_id": "m", "workspace_id": "ws2"},
        ):
            self.assertEqual(client.get("/api/rag/multi/m/export.json").status_code, 404)


if __name__ == "__main__":
    unittest.main()
