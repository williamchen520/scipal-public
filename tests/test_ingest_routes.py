"""Route tests for the async ingest endpoints."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask

from routes.ingest import build_ingest_blueprint


class FakeService:
    def __init__(self) -> None:
        self.tasks = {}

    def start(self, pmc_ids, *, batch_size=None, requested_by="system", workspace_id="ws_default"):
        if not pmc_ids:
            raise ValueError("pmc_ids must not be empty")
        task_id = "ing_test"
        self.tasks[task_id] = {
            "task_id": task_id,
            "status": "queued",
            "total": len(pmc_ids),
            "batch_size": batch_size or 5,
            "requested_by": requested_by,
            "workspace_id": workspace_id,
        }
        return task_id

    def status(self, task_id, workspace_id=None):
        task = self.tasks.get(task_id)
        if task is None:
            return None
        if workspace_id and task.get("workspace_id") != workspace_id:
            return None
        return task

    def cancel(self, task_id, workspace_id=None):
        if task_id not in self.tasks:
            return False
        if workspace_id and self.tasks[task_id].get("workspace_id") != workspace_id:
            return False
        self.tasks[task_id]["status"] = "cancelled"
        return True


def make_app(service, embed_rows=None):
    app = Flask(__name__)
    app.register_blueprint(
        build_ingest_blueprint(
            get_service=lambda: service, log=app.logger, embed_rows=embed_rows
        )
    )
    return app


class IngestRoutesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = FakeService()
        os.environ.setdefault("SCIPAL_INTERNAL_TOKEN", "test-token")
        self.client = make_app(self.service).test_client()
        self.client.environ_base["HTTP_X_SCIPAL_INTERNAL_TOKEN"] = "test-token"

    def test_submit_returns_202_and_task_id(self) -> None:
        resp = self.client.post("/api/ingest", json={"pmc_ids": ["PMC1", "PMC2"], "batch_size": 5})
        self.assertEqual(resp.status_code, 202)
        body = resp.get_json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["task_id"], "ing_test")

    def test_empty_ids_rejected(self) -> None:
        resp = self.client.post("/api/ingest", json={"pmc_ids": []})
        self.assertEqual(resp.status_code, 400)

    def test_status_unknown_returns_404(self) -> None:
        resp = self.client.get("/api/ingest/ing_missing")
        self.assertEqual(resp.status_code, 404)

    def test_cancel_and_status(self) -> None:
        self.client.post("/api/ingest", json={"pmc_ids": ["PMC1"]})
        self.assertEqual(self.client.post("/api/ingest/ing_test/cancel").status_code, 200)
        body = self.client.get("/api/ingest/ing_test").get_json()
        self.assertEqual(body["task"]["status"], "cancelled")


    def test_workspace_scoped_status(self) -> None:
        self.client.post("/api/ingest", json={"pmc_ids": ["PMC1"]})
        self.assertEqual(self.client.get("/api/ingest/ing_test").status_code, 200)
        resp = self.client.get(
            "/api/ingest/ing_test", headers={"X-SCIPAL-Workspace-Id": "ws_other"}
        )
        self.assertEqual(resp.status_code, 404)

    def test_embed_bridge_writes_through_callback(self) -> None:
        seen = []

        def embed_rows(rows):
            seen.extend(rows)
            return len(rows)

        client = make_app(self.service, embed_rows=embed_rows).test_client()
        client.environ_base["HTTP_X_SCIPAL_INTERNAL_TOKEN"] = "test-token"
        resp = client.post("/api/embed", json={"rows": [{"para_id": "p1", "text": "x"}]})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["count"], 1)
        self.assertEqual(seen[0]["para_id"], "p1")

    def test_embed_disabled_returns_503(self) -> None:
        resp = self.client.post("/api/embed", json={"rows": [{"para_id": "p1"}]})
        self.assertEqual(resp.status_code, 503)

    def test_internal_token_required_for_ingest_and_embed(self) -> None:
        bare = make_app(self.service).test_client()
        with mock.patch.dict(os.environ, {"SCIPAL_INTERNAL_TOKEN": ""}):
            self.assertEqual(
                bare.post("/api/ingest", json={"pmc_ids": ["PMC1"]}).status_code, 503
            )
        with mock.patch.dict(os.environ, {"SCIPAL_INTERNAL_TOKEN": "t"}):
            self.assertEqual(
                bare.post("/api/ingest", json={"pmc_ids": ["PMC1"]}).status_code, 401
            )
            self.assertEqual(
                bare.post("/api/ingest/ing_test/cancel").status_code, 401
            )
            self.assertEqual(
                bare.post("/api/embed", json={"rows": []}).status_code, 401
            )
            bare.environ_base["HTTP_X_SCIPAL_INTERNAL_TOKEN"] = "t"
            self.assertEqual(
                bare.post("/api/ingest", json={"pmc_ids": ["PMC1"]}).status_code, 202
            )

    def test_start_rejects_oversize_invalid_pmcid_and_queue_full(self) -> None:
        self.assertEqual(
            self.client.post(
                "/api/ingest", json={"pmc_ids": ["PMC1"] * 2001}
            ).status_code,
            413,
        )
        self.assertEqual(
            self.client.post(
                "/api/ingest", json={"pmc_ids": ["bad"]}
            ).status_code,
            400,
        )
        from services.search.ingest import IngestQueueFull

        with mock.patch.object(
            self.service, "start", side_effect=IngestQueueFull("full")
        ):
            self.assertEqual(
                self.client.post(
                    "/api/ingest", json={"pmc_ids": ["PMC1"]}
                ).status_code,
                503,
            )

    def test_embed_validates_rows_and_maps_errors(self) -> None:
        def failing_rows(rows):
            raise RuntimeError("boom secret")

        client = make_app(self.service, embed_rows=failing_rows).test_client()
        client.environ_base["HTTP_X_SCIPAL_INTERNAL_TOKEN"] = "test-token"
        self.assertEqual(
            client.post("/api/embed", json={"rows": []}).status_code, 400
        )
        self.assertEqual(
            client.post(
                "/api/embed", json={"rows": [{"para_id": "p"}] * 257}
            ).status_code,
            400,
        )
        self.assertEqual(
            client.post(
                "/api/embed", json={"rows": [{"para_id": "p"}]}
            ).status_code,
            500,
        )


if __name__ == "__main__":
    unittest.main()
