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
        self.human_patch = mock.patch("routes.bio.require_human_action")
        self.human_patch.start()
        self.addCleanup(self.human_patch.stop)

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

    def test_create_run_accepts_execution_api_v1_envelope(self):
        self._session()
        body = {
            "api_version": "v1",
            "workspace_id": "ws_1",
            "run_id": "external_run_1",
            "trace_id": "trace_ext_1",
            "idempotency_key": "idem_ext_1",
            "tool": {"tool_id": "t1", "tool_version": "1.0.0"},
            "inputs": [{
                "contract_version": "1.1", "format": "vcf",
                "uri": "sample.vcf", "checksum": "sha256:" + "a" * 64,
                "artifact_id": "a1",
            }],
        }
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.create_bio_run", return_value={"run_id": "bio_1", "status": "queued"}) as create:
            response = self.client.post("/api/bio/runs", json=body)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["api_version"], "execution-api/v1")
        self.assertEqual(response.json["run_id"], "bio_1")
        self.assertEqual(response.json["external_run_id"], "external_run_1")
        self.assertEqual(response.json["correlation_id"], "external_run_1")
        self.assertEqual(response.json["trace_id"], "trace_ext_1")
        self.assertEqual(create.call_args.args[0:2], ("ws_1", "u1"))

    def test_create_run_external_api_error_preserves_code(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.create_bio_run") as create:
            response = self.client.post("/api/bio/runs", json={
                "api_version": "execution-api/v2",
            })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["code"], "unsupported_api_version")
        create.assert_not_called()

    def test_create_run_external_accepts_waiting_human_status(self):
        self._session()
        body = {
            "api_version": "v1",
            "workspace_id": "ws_1",
            "run_id": "external_run_3",
            "idempotency_key": "idem_ext_3",
            "tool": {"tool_id": "t1", "tool_version": "1.0.0"},
            "inputs": [{
                "contract_version": "1.1", "format": "vcf",
                "uri": "sample.vcf", "checksum": "sha256:" + "a" * 64,
                "artifact_id": "a1",
            }],
        }
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch(
                 "routes.bio.create_bio_run",
                 return_value={"run_id": "bio_1", "status": "waiting_human"},
             ):
            response = self.client.post("/api/bio/runs", json=body)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["status"], "waiting_human")

    def test_create_run_external_workspace_mismatch_preserves_code(self):
        self._session()
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.create_bio_run") as create:
            response = self.client.post("/api/bio/runs", json={
                "api_version": "v1",
                "workspace_id": "ws_2",
                "run_id": "external_run_2",
                "idempotency_key": "idem_ext_2",
                "tool": {"tool_id": "t1", "tool_version": "1.0.0"},
                "inputs": [{
                    "contract_version": "1.1", "format": "vcf",
                    "uri": "sample.vcf", "checksum": "sha256:" + "a" * 64,
                    "artifact_id": "a1",
                }],
            })
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json["code"], "workspace_mismatch")
        create.assert_not_called()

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

    def test_register_data_asset(self):
        from services.runtime.execution_sites import SiteRegistryError

        self._session()
        payload = {"site_id": "site_1", "uri": "s3://bucket/x.vcf"}
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.SiteRegistry") as registry:
            registry.return_value.register_data_asset.return_value = {"asset_id": "da_1"}
            response = self.client.post("/api/bio/data-assets", json=payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["asset_id"], "da_1")
        registry.return_value.register_data_asset.assert_called_once_with(
            "ws_1", "u1", payload
        )
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.SiteRegistry") as registry:
            registry.return_value.register_data_asset.side_effect = SiteRegistryError(
                "site missing", "site_not_found"
            )
            failed = self.client.post("/api/bio/data-assets", json=payload)
        self.assertEqual(failed.status_code, 400)
        self.assertEqual(failed.json["code"], "site_not_found")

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
