"""Arbitration object ownership (W1 1B)."""
from __future__ import annotations

import unittest
from types import SimpleNamespace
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


class ArbitrationWriteRouteTests(unittest.TestCase):
    def _client(self):
        app = Flask(__name__)
        app.register_blueprint(build_arbitration_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        return app.test_client()

    def _claim(self, workspace_id="ws1", owner_id="alice"):
        return {
            "claim_id": "c1",
            "workspace_id": workspace_id,
            "owner_id": owner_id,
            "evidence": [],
        }

    def test_ticket_action_open_and_transition(self) -> None:
        client = self._client()
        case = SimpleNamespace(case_id="case_1")
        with mock.patch(
            "routes.arbitration.pg_read.get_claim", return_value=self._claim()
        ), mock.patch("routes.arbitration.ArbitrationService") as service_cls:
            service = service_cls.return_value
            service.ensure_claim_case.return_value = case
            service.store.state.return_value = "pending"
            opened = client.post(
                "/api/arbitration/tickets/c1/action", json={"action": "open"}
            )
            service.transition_claim.return_value = SimpleNamespace(
                state="accepted_main"
            )
            moved = client.post(
                "/api/arbitration/tickets/c1/action",
                json={"action": "accept_main"},
            )
        self.assertEqual(opened.status_code, 200)
        self.assertEqual(opened.get_json()["state"], "pending")
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.get_json()["state"], "accepted_main")

    def test_ticket_action_value_error_returns_400(self) -> None:
        client = self._client()
        with mock.patch(
            "routes.arbitration.pg_read.get_claim", return_value=self._claim()
        ), mock.patch("routes.arbitration.ArbitrationService") as service_cls:
            service_cls.return_value.transition_claim.side_effect = ValueError(
                "invalid transition"
            )
            response = client.post(
                "/api/arbitration/tickets/c1/action", json={"action": "bogus"}
            )
        self.assertEqual(response.status_code, 400)

    def test_case_action_and_feedback(self) -> None:
        client = self._client()
        case = SimpleNamespace(subject=SimpleNamespace(workspace_id="ws1"))
        with mock.patch("routes.arbitration.ArbitrationService") as service_cls:
            service = service_cls.return_value
            service.get_case.return_value = case
            service.transition_case.return_value = SimpleNamespace(
                state="accepted_main"
            )
            moved = client.post(
                "/api/arbitration/cases/case_1/action", json={"action": "accept"}
            )
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.get_json()["state"], "accepted_main")
        feedback = SimpleNamespace(feedback_id="fb_1")
        with mock.patch(
            "routes.arbitration.ArbitrationService"
        ) as service_cls, mock.patch(
            "routes.arbitration.ArbitrationFeedback", return_value=feedback
        ):
            service = service_cls.return_value
            service.get_case.return_value = case
            service.store.get_feedback.return_value = {"feedback_id": "fb_1"}
            created = client.post(
                "/api/arbitration/cases/case_1/feedback",
                json={"target_agent_id": "p1"},
            )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.get_json()["feedback"]["feedback_id"], "fb_1")
        with mock.patch(
            "routes.arbitration.ArbitrationService"
        ) as service_cls, mock.patch(
            "routes.arbitration.ArbitrationFeedback",
            side_effect=ValueError("bad bounds"),
        ):
            service_cls.return_value.get_case.return_value = case
            invalid = client.post(
                "/api/arbitration/cases/case_1/feedback",
                json={"bounds": "bad"},
            )
        self.assertEqual(invalid.status_code, 400)
        with mock.patch("routes.arbitration.ArbitrationService") as service_cls:
            service_cls.return_value.get_case.return_value = None
            missing = client.post(
                "/api/arbitration/cases/case_1/feedback", json={}
            )
        self.assertEqual(missing.status_code, 404)

    def test_write_cross_workspace_claim_is_404(self) -> None:
        client = self._client()
        with mock.patch(
            "routes.arbitration.pg_read.get_claim",
            return_value=self._claim(workspace_id="ws2", owner_id="bob"),
        ), mock.patch("routes.arbitration.ArbitrationService") as service_cls:
            response = client.post(
                "/api/arbitration/tickets/c1/action", json={"action": "open"}
            )
        self.assertEqual(response.status_code, 404)
        service_cls.assert_not_called()


if __name__ == "__main__":
    unittest.main()
