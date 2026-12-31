"""Hypothesis write route contracts."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.hypotheses import build_hypotheses_blueprint
from services.security.principal import Principal, set_current


class HypothesesWriteRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(build_hypotheses_blueprint())

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        self.client = app.test_client()

    def test_create_hypothesis_success_and_validation(self) -> None:
        row = {"hypothesis_id": "h1", "title": "T", "statement": "S"}
        with mock.patch(
            "routes.hypotheses.registry.create_hypothesis", return_value=row
        ) as create:
            response = self.client.post(
                "/api/hypotheses",
                json={"title": "T", "statement": "S", "rationale": "R"},
            )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.get_json()["ok"])
        self.assertEqual(response.get_json()["hypothesis"]["hypothesis_id"], "h1")
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["owner_id"], "alice")
        self.assertEqual(kwargs["workspace_id"], "ws1")
        self.assertEqual(
            self.client.post("/api/hypotheses", json=[]).status_code, 400
        )
        with mock.patch(
            "routes.hypotheses.registry.create_hypothesis",
            side_effect=ValueError("title and statement required"),
        ):
            invalid = self.client.post("/api/hypotheses", json={})
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(invalid.get_json()["ok"])

    def test_action_unsupported_and_delegates(self) -> None:
        row = {"hypothesis_id": "h1", "workspace_id": "ws1", "owner_id": "alice"}
        with mock.patch(
            "routes.hypotheses.registry.get_hypothesis", return_value=row
        ):
            unsupported = self.client.post(
                "/api/hypotheses/h1/actions", json={"action": "bogus"}
            )
        self.assertEqual(unsupported.status_code, 400)
        with mock.patch(
            "routes.hypotheses.registry.get_hypothesis", return_value=row
        ), mock.patch(
            "routes.hypotheses.registry.add_version", return_value={"version": 2}
        ) as version:
            added = self.client.post(
                "/api/hypotheses/h1/actions",
                json={"action": "add_version", "statement": "new"},
            )
        self.assertEqual(added.status_code, 200)
        self.assertEqual(added.get_json()["result"]["version"], 2)
        version.assert_called_once()
        with mock.patch(
            "routes.hypotheses.registry.get_hypothesis", return_value=row
        ), mock.patch(
            "routes.hypotheses.candidates.add_mechanism",
            return_value={"mechanism_id": "m1"},
        ) as mechanism:
            added_mechanism = self.client.post(
                "/api/hypotheses/h1/actions",
                json={"action": "add_mechanism", "label": "M"},
            )
        self.assertEqual(added_mechanism.status_code, 200)
        mechanism.assert_called_once()
        with mock.patch(
            "routes.hypotheses.registry.get_hypothesis", return_value=row
        ), mock.patch(
            "routes.hypotheses.candidates.collect", return_value={"added": 1}
        ) as collect:
            collected = self.client.post(
                "/api/hypotheses/h1/actions",
                json={"action": "collect", "query": "q"},
            )
        self.assertEqual(collected.status_code, 200)
        self.assertEqual(collect.call_args.kwargs["limit"], 10)
        with mock.patch(
            "routes.hypotheses.registry.get_hypothesis", return_value=row
        ), mock.patch(
            "routes.hypotheses.registry.add_version",
            side_effect=ValueError("hypothesis not found"),
        ):
            missing = self.client.post(
                "/api/hypotheses/h1/actions",
                json={"action": "add_version", "statement": "new"},
            )
        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()
