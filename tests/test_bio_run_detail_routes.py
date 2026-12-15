"""W3: run artifacts and QC-review routes."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint


class BioRunDetailRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_artifacts(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1", "artifact_refs": [{"artifact_id": "a1"}]}):
            response = self.client.get("/api/bio/runs/run_1/artifacts")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["artifacts"][0]["artifact_id"], "a1")

    def test_reviews(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.list_reviews_by_subject.return_value = [{"review_id": "r1"}]
            response = self.client.get("/api/bio/runs/run_1/reviews")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["reviews"][0]["review_id"], "r1")

    def test_create_review_injects_run_subject(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value={"run_id": "run_1"}), \
             mock.patch("routes.bio.BioCaseRegistry") as registry:
            registry.return_value.add_review.return_value = {"review_id": "r2"}
            response = self.client.post("/api/bio/runs/run_1/reviews", json={"verdict": "needs_work"})
        self.assertEqual(response.status_code, 201)
        payload = registry.return_value.add_review.call_args.args[2]
        self.assertEqual(payload["subject_type"], "run")
        self.assertEqual(payload["subject_id"], "run_1")

    def test_missing_run(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value=None):
            response = self.client.get("/api/bio/runs/nope/artifacts")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
