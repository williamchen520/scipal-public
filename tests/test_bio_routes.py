"""Bio tool/run API route tests."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.bio import build_bio_blueprint


class BioRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()

    def _session(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_requires_authentication(self):
        self.assertEqual(self.client.get("/api/bio/tools").status_code, 401)

    def test_register_tool(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.register_tool", return_value={"tool_id": "t1"}) as register:
            response = self.client.post("/api/bio/tools", json={"tool_id": "t1"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(register.call_args.args, ("ws_1", "u1", {"tool_id": "t1"}))

    def test_create_run(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.create_bio_run", return_value={"run_id": "bio_1"}) as create:
            response = self.client.post("/api/bio/runs", json={"tool_id": "t1", "tool_version": "1.0.0"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(create.call_args.args[0:2], ("ws_1", "u1"))

    def test_get_run_not_found(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value=None):
            response = self.client.get("/api/bio/runs/nope")
        self.assertEqual(response.status_code, 404)

    def test_register_site(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.SiteRegistry") as cls:
            cls.return_value.register_site.return_value = {"site_id": "site_1"}
            response = self.client.post("/api/bio/sites", json={"site_id": "site_1"})
        self.assertEqual(response.status_code, 201)
        cls.return_value.register_site.assert_called_once_with("ws_1", "u1", {"site_id": "site_1"})

    def test_list_sites(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.SiteRegistry") as cls:
            cls.return_value.list_sites.return_value = [{"site_id": "site_1"}]
            response = self.client.get("/api/bio/sites")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["sites"], [{"site_id": "site_1"}])

    def test_schedule_denial_returns_code(self):
        from services.runtime.execution_sites import SiteRegistryError
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.SiteRegistry") as cls:
            cls.return_value.schedule.side_effect = SiteRegistryError("locality", "data_locality_denied")
            response = self.client.post("/api/bio/schedule", json={"site_policy": "require"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["code"], "data_locality_denied")


if __name__ == "__main__":
    unittest.main()
