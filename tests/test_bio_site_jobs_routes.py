"""B2b: site job and runner-token route tests."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint
from services.runtime.execution_sites import SiteRegistryError
from services.runtime.site_jobs import SiteJobError


class BioSiteJobRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        self.human_patch = mock.patch("routes.bio.require_human_action")
        self.human_patch.start()
        self.addCleanup(self.human_patch.stop)
        self.manage_patch = mock.patch("routes.bio.require_service_authorization")
        self.manage_patch.start()
        self.addCleanup(self.manage_patch.stop)

    def _session(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_issue_runner_token(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.SiteRegistry") as sites, \
             mock.patch("routes.bio.SiteJobRegistry") as jobs:
            sites.return_value.get_site.return_value = {"site_id": "site_1"}
            jobs.return_value.issue_token.return_value = {"site_id": "site_1", "token": "srt_x"}
            response = self.client.post("/api/bio/sites/site_1/runner-token")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["token"], "srt_x")

    def test_issue_runner_token_missing_site(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.SiteRegistry") as sites:
            sites.return_value.get_site.return_value = None
            response = self.client.post("/api/bio/sites/nope/runner-token")
        self.assertEqual(response.status_code, 404)

    def test_create_site_job(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.SiteJobRegistry") as jobs:
            jobs.return_value.enqueue.return_value = {"job_id": "sitejob_1"}
            response = self.client.post("/api/bio/site-jobs", json={"site_id": "site_1", "bundle": {}})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["job_id"], "sitejob_1")

    def test_claim_with_runner_token(self):
        with mock.patch("routes.bio.SiteJobRegistry") as jobs:
            jobs.return_value.claim.return_value = {"job_id": "sitejob_1", "status": "running"}
            response = self.client.post("/api/bio/site-jobs/claim", headers={"X-SCIPAL-Runner-Token": "srt_x"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["job"]["job_id"], "sitejob_1")
        jobs.return_value.claim.assert_called_once_with("srt_x")

    def test_claim_invalid_token(self):
        with mock.patch("routes.bio.SiteJobRegistry") as jobs:
            jobs.return_value.claim.side_effect = SiteJobError("bad", "invalid_site_token")
            response = self.client.post("/api/bio/site-jobs/claim", headers={"X-SCIPAL-Runner-Token": "bad"})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json["code"], "invalid_site_token")

    def test_complete_site_job(self):
        with mock.patch("routes.bio.SiteJobRegistry") as jobs:
            jobs.return_value.complete.return_value = {"job_id": "sitejob_1", "status": "completed"}
            response = self.client.post(
                "/api/bio/site-jobs/sitejob_1/complete",
                headers={"X-SCIPAL-Runner-Token": "srt_x"},
                json={"result": {"status": "completed"}},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["job"]["status"], "completed")


if __name__ == "__main__":
    unittest.main()
