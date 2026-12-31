"""Systematic review project ownership (W1 1C)."""
from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask, g

from routes.systematic_review import build_systematic_review_blueprint


class SystematicOwnershipTest(unittest.TestCase):
    def test_other_workspace_project_is_404(self):
        app = Flask(__name__)
        app.register_blueprint(build_systematic_review_blueprint(db_path="unused", log=app.logger))
        client = app.test_client()
        with mock.patch("routes.systematic_review.pg_systematic.can_access", return_value=False):
            self.assertEqual(client.get("/api/review-projects/p1").status_code, 404)


class SystematicIdentityTest(unittest.TestCase):
    def make_client(self):
        app = Flask(__name__)
        app.register_blueprint(
            build_systematic_review_blueprint(db_path="unused", log=app.logger)
        )

        @app.before_request
        def _server_owner():
            g.owner = "alice"

        return app.test_client()

    def test_screen_uses_server_actor_not_client_reviewer(self):
        client = self.make_client()
        with mock.patch("routes.systematic_review.require_human_action"), mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.screen"
        ) as screen, mock.patch(
            "routes.systematic_review.pg_systematic.prisma", return_value={}
        ), mock.patch(
            "routes.systematic_review.pg_systematic.log_event"
        ), mock.patch(
            "routes.systematic_review.notifications.notify"
        ):
            response = client.post(
                "/api/review-projects/p1/screen",
                json={
                    "paper_id": "paper",
                    "decision": "include",
                    "reviewer": "spoofed",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(screen.call_args.args[4], "alice")

    def test_adjudicate_uses_server_actor_not_client_editor(self):
        client = self.make_client()
        with mock.patch("routes.systematic_review.require_human_action"), mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.adjudicate"
        ) as adjudicate, mock.patch(
            "routes.systematic_review.pg_systematic.prisma", return_value={}
        ), mock.patch(
            "routes.systematic_review.pg_systematic.conflicts", return_value=[]
        ), mock.patch(
            "routes.systematic_review.pg_systematic.log_event"
        ), mock.patch(
            "routes.systematic_review.notifications.notify"
        ):
            response = client.post(
                "/api/review-projects/p1/adjudicate",
                json={
                    "paper_id": "paper",
                    "decision": "include",
                    "editor": "spoofed",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(adjudicate.call_args.args[4], "alice")


if __name__ == "__main__":
    unittest.main()
