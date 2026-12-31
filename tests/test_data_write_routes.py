"""Data sandbox write routes (store/policy mocked; not PG-gated)."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from plugins.data_sandbox.routes import build_data_blueprint


class DataWriteRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(
            build_data_blueprint(db_path="unused", log=app.logger)
        )
        self.client = app.test_client()

    def test_open_session_defaults_and_delegates(self) -> None:
        with mock.patch(
            "plugins.data_sandbox.routes.session.open_session",
            return_value={"data_class": "raw", "cloud": False},
        ) as open_session:
            response = self.client.post("/api/data/session", json={})
        self.assertEqual(response.status_code, 200)
        open_session.assert_called_once_with("raw")
        with mock.patch(
            "plugins.data_sandbox.routes.session.open_session",
            return_value={"data_class": "public", "cloud": True},
        ) as open_session:
            self.client.post("/api/data/session", json={"data_class": "public"})
        open_session.assert_called_once_with("public")

    def test_profile_requires_args_and_writes_artifacts(self) -> None:
        self.assertEqual(
            self.client.post("/api/data/profile", json={}).status_code, 400
        )
        with mock.patch(
            "plugins.data_sandbox.routes.policy.load_table",
            return_value=[1, 2, 3],
        ), mock.patch(
            "plugins.data_sandbox.routes.store.create_project"
        ) as create, mock.patch(
            "plugins.data_sandbox.routes.store.write_profile",
            return_value={"id": "prof"},
        ), mock.patch(
            "plugins.data_sandbox.routes.store.write_sample",
            return_value={"id": "samp"},
        ):
            response = self.client.post(
                "/api/data/profile",
                json={"path": "cohort.csv", "project_id": "p1"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["rows"], 3)
        create.assert_called_once()
        with mock.patch(
            "plugins.data_sandbox.routes.policy.load_table",
            side_effect=RuntimeError("boom"),
        ):
            failed = self.client.post(
                "/api/data/profile",
                json={"path": "cohort.csv", "project_id": "p1"},
            )
        self.assertEqual(failed.status_code, 500)

    def test_aggregate_requires_args_and_writes_artifact(self) -> None:
        self.assertEqual(
            self.client.post("/api/data/aggregate", json={}).status_code, 400
        )
        with mock.patch(
            "plugins.data_sandbox.routes.policy.load_table",
            return_value=[1, 2],
        ), mock.patch(
            "plugins.data_sandbox.routes.store.load_manifest", return_value={}
        ), mock.patch(
            "plugins.data_sandbox.routes.store.create_project"
        ) as create, mock.patch(
            "plugins.data_sandbox.routes.store.write_aggregate",
            return_value={"id": "agg"},
        ) as write:
            response = self.client.post(
                "/api/data/aggregate",
                json={
                    "path": "cohort.csv",
                    "project_id": "p1",
                    "group_by": ["sex"],
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["artifact"]["id"], "agg")
        create.assert_called_once()
        write.assert_called_once()
        with mock.patch(
            "plugins.data_sandbox.routes.policy.load_table",
            side_effect=RuntimeError("boom"),
        ):
            failed = self.client.post(
                "/api/data/aggregate",
                json={"path": "c.csv", "project_id": "p1", "group_by": ["sex"]},
            )
        self.assertEqual(failed.status_code, 400)

    def test_sample_requires_args_and_writes_artifact(self) -> None:
        self.assertEqual(
            self.client.post("/api/data/sample", json={}).status_code, 400
        )
        with mock.patch(
            "plugins.data_sandbox.routes.policy.load_table",
            return_value=[1],
        ), mock.patch(
            "plugins.data_sandbox.routes.store.load_manifest", return_value={}
        ), mock.patch(
            "plugins.data_sandbox.routes.store.create_project"
        ) as create, mock.patch(
            "plugins.data_sandbox.routes.store.write_sample",
            return_value={"id": "samp"},
        ):
            response = self.client.post(
                "/api/data/sample",
                json={"path": "cohort.csv", "project_id": "p1"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["artifact"]["id"], "samp")
        create.assert_called_once()

    def test_artifact_update_requires_project_and_maps_missing(self) -> None:
        self.assertEqual(
            self.client.put("/api/data/artifacts/a1", json={"content": "x"}).status_code,
            400,
        )
        with mock.patch(
            "plugins.data_sandbox.routes.store.update_artifact",
            return_value={"id": "a1", "version": 2},
        ) as update:
            response = self.client.put(
                "/api/data/artifacts/a1?project_id=p1",
                json={"content": "x"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["version"], 2)
        update.assert_called_once()
        with mock.patch(
            "plugins.data_sandbox.routes.store.update_artifact",
            side_effect=KeyError("missing"),
        ):
            missing = self.client.put(
                "/api/data/artifacts/a1?project_id=p1", json={"content": "x"}
            )
        self.assertEqual(missing.status_code, 404)

    def test_validate_requires_project_and_delegates(self) -> None:
        self.assertEqual(
            self.client.post("/api/data/artifacts/a1/validate", json={}).status_code,
            400,
        )
        with mock.patch(
            "plugins.data_sandbox.routes.store.validate_artifact",
            return_value={"ok": True, "reasons": []},
        ) as validate:
            response = self.client.post(
                "/api/data/artifacts/a1/validate", json={"project_id": "p1"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])
        validate.assert_called_once()

    def test_cloud_gate_requires_ids_and_delegates(self) -> None:
        self.assertEqual(
            self.client.post("/api/data/cloud-gate", json={}).status_code, 400
        )
        with mock.patch(
            "plugins.data_sandbox.routes.store.cloud_gate",
            return_value={"allow": True},
        ) as gate:
            response = self.client.post(
                "/api/data/cloud-gate",
                json={
                    "project_id": "p1",
                    "artifact_id": "a1",
                    "provider": "deepseek",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["allow"])
        gate.assert_called_once_with("default", "p1", "a1", "deepseek")

    def test_cloud_send_requires_ids_and_delegates(self) -> None:
        self.assertEqual(
            self.client.post("/api/data/cloud-send", json={}).status_code, 400
        )
        with mock.patch(
            "plugins.data_sandbox.routes.store.log_cloud_send",
            return_value={"allow": True},
        ) as send:
            response = self.client.post(
                "/api/data/cloud-send",
                json={
                    "project_id": "p1",
                    "artifact_id": "a1",
                    "provider": "deepseek",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["allow"])
        send.assert_called_once_with("default", "p1", "a1", "deepseek")

    def test_audit_lists_events_with_project_filter(self) -> None:
        with mock.patch(
            "plugins.data_sandbox.routes.audit.list_events",
            return_value=[{"action": "cloud_send"}],
        ) as events:
            response = self.client.get("/api/data/audit?project_id=p1&limit=5")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["events"][0]["action"], "cloud_send")
        events.assert_called_once_with("default", "p1", limit=5)


if __name__ == "__main__":
    unittest.main()
