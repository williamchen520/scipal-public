"""RAG control plane write capability route tests."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.rag_control import build_rag_control_blueprint
from services.db.idempotency import IdempotencyConflict, IdempotencyInProgress
from services.rag_control.adjudication import AdjudicationError
from services.rag_control.assignments import AssignmentError
from services.rag_control.finalization import FinalizationError
from services.rag_control.gateway import GatewayError
from services.rag_control.ledger import LedgerError
from services.rag_control.models import ModelError
from services.rag_control.plans import PlanError


class RagControlWriteRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(build_rag_control_blueprint())
        self.client = app.test_client()

    def _login(self, user_id: str = "alice", workspace_id: str = "ws") -> None:
        with self.client.session_transaction() as session:
            session["user_id"] = user_id
            session["workspace_id"] = workspace_id

    @staticmethod
    def _worker() -> dict:
        return {"X-SCIPAL-RAG-Worker-Token": "secret"}

    @staticmethod
    def _worker_env():
        return mock.patch.dict("os.environ", {"SCIPAL_RAG_WORKER_TOKEN": "secret"})

    def test_plan_create_returns_201_and_maps_plan_error(self) -> None:
        self._login()
        with mock.patch(
            "routes.rag_control.create_plan",
            return_value={"plan_id": "p1", "status": "proposed"},
        ) as create:
            response = self.client.post(
                "/api/rag/plans",
                json={"intent": "i", "steps": [{"action": "rag_query"}]},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["plan_id"], "p1")
        create.assert_called_once_with(
            intent="i",
            steps=[{"action": "rag_query"}],
            created_by="alice",
        )
        with mock.patch(
            "routes.rag_control.create_plan", side_effect=PlanError("bad steps")
        ):
            response = self.client.post("/api/rag/plans", json={"intent": "i", "steps": []})
        self.assertEqual(response.status_code, 400)

    def test_plan_approve_returns_plan_and_maps_errors(self) -> None:
        self._login()
        with mock.patch(
            "routes.rag_control.approve_plan",
            return_value={"plan_id": "p1", "status": "approved"},
        ) as approve:
            response = self.client.post(
                "/api/rag/plans/p1/approve", json={"plan_hash": "h1"}
            )
        self.assertEqual(response.status_code, 200)
        approve.assert_called_once_with(
            plan_id="p1", approved_by="alice", plan_hash="h1"
        )
        with mock.patch(
            "routes.rag_control.approve_plan", side_effect=PlanError("hash mismatch")
        ):
            response = self.client.post(
                "/api/rag/plans/p1/approve", json={"plan_hash": "x"}
            )
        self.assertEqual(response.status_code, 400)
        with mock.patch("routes.rag_control.approve_plan", return_value=None):
            response = self.client.post(
                "/api/rag/plans/p1/approve", json={"plan_hash": "x"}
            )
        self.assertEqual(response.status_code, 404)

    def test_plan_dispatch_and_cancel_map_errors(self) -> None:
        self._login()
        with mock.patch(
            "routes.rag_control.dispatch_plan",
            return_value={"plan_id": "p1", "status": "dispatched"},
        ) as dispatch:
            response = self.client.post("/api/rag/plans/p1/dispatch")
        self.assertEqual(response.status_code, 200)
        dispatch.assert_called_once_with(plan_id="p1")
        with mock.patch(
            "routes.rag_control.dispatch_plan", side_effect=PlanError("not approved")
        ):
            self.assertEqual(
                self.client.post("/api/rag/plans/p1/dispatch").status_code, 400
            )
        with mock.patch("routes.rag_control.dispatch_plan", return_value=None):
            self.assertEqual(
                self.client.post("/api/rag/plans/p1/dispatch").status_code, 404
            )
        with mock.patch("routes.rag_control.cancel_plan", return_value=True):
            response = self.client.post("/api/rag/plans/p1/cancel")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"ok": True, "plan_id": "p1"})
        with mock.patch("routes.rag_control.cancel_plan", return_value=False):
            self.assertEqual(
                self.client.post("/api/rag/plans/p1/cancel").status_code, 404
            )

    def test_job_lease_heartbeat_complete_and_fail(self) -> None:
        with self._worker_env(), mock.patch(
            "routes.rag_control.lease_job", return_value={"job_id": "j1"}
        ) as lease, mock.patch(
            "routes.rag_control.heartbeat", return_value=True
        ) as beat:
            lease_response = self.client.post(
                "/api/rag/jobs/lease",
                json={"worker_id": "w1"},
                headers=self._worker(),
            )
            beat_response = self.client.post(
                "/api/rag/jobs/j1/heartbeat",
                json={"worker_id": "w1"},
                headers=self._worker(),
            )
        self.assertEqual(lease_response.status_code, 200)
        self.assertEqual(lease_response.get_json(), {"job": {"job_id": "j1"}})
        lease.assert_called_once_with(worker_id="w1", lease_seconds=60)
        self.assertEqual(beat_response.status_code, 200)
        self.assertEqual(beat_response.get_json(), {"ok": True})
        beat.assert_called_once_with(job_id="j1", worker_id="w1", lease_seconds=60)
        with self._worker_env(), mock.patch(
            "routes.rag_control.lease_job", return_value=None
        ):
            response = self.client.post(
                "/api/rag/jobs/lease",
                json={"worker_id": "w1"},
                headers=self._worker(),
            )
        self.assertEqual(response.get_json(), {"job": None})
        with self._worker_env(), mock.patch(
            "routes.rag_control.complete_job",
            return_value={"job_id": "j1", "status": "completed"},
        ) as complete:
            response = self.client.post(
                "/api/rag/jobs/j1/complete",
                json={"worker_id": "w1", "evidence": [{"e": 1}]},
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 200)
        complete.assert_called_once_with(
            job_id="j1",
            worker_id="w1",
            payload={"worker_id": "w1", "evidence": [{"e": 1}]},
            evidence=[{"e": 1}],
        )
        with self._worker_env(), mock.patch(
            "routes.rag_control.complete_job", return_value=None
        ):
            response = self.client.post(
                "/api/rag/jobs/j1/complete",
                json={"worker_id": "w1"},
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 409)
        with self._worker_env(), mock.patch(
            "routes.rag_control.fail_job",
            return_value={"job_id": "j1", "status": "failed"},
        ) as fail:
            response = self.client.post(
                "/api/rag/jobs/j1/fail",
                json={"worker_id": "w1", "error": "boom"},
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 200)
        fail.assert_called_once_with(job_id="j1", worker_id="w1", error="boom")
        with self._worker_env(), mock.patch(
            "routes.rag_control.fail_job", return_value=None
        ):
            response = self.client.post(
                "/api/rag/jobs/j1/fail",
                json={"worker_id": "w1"},
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 409)

    def test_binding_register_maps_model_error(self) -> None:
        with self._worker_env(), mock.patch(
            "routes.rag_control.register_binding",
            return_value={"binding_id": "b1"},
        ) as register:
            response = self.client.post(
                "/api/rag/index-bindings",
                json={
                    "rag_id": "code",
                    "library_id": "lib",
                    "index_name": "idx",
                    "embedding_model": "m",
                    "dimension": 8,
                },
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 201)
        kwargs = register.call_args.kwargs
        self.assertEqual(kwargs["rag_id"], "code")
        self.assertEqual(kwargs["library_id"], "lib")
        self.assertEqual(kwargs["dimension"], 8)
        self.assertEqual(kwargs["schema_version"], 1)
        self.assertEqual(kwargs["status"], "active")
        with self._worker_env(), mock.patch(
            "routes.rag_control.register_binding",
            side_effect=ModelError("bad dimension"),
        ):
            response = self.client.post(
                "/api/rag/index-bindings",
                json={"rag_id": "code"},
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 400)

    def test_evidence_append_results_and_errors(self) -> None:
        with self._worker_env(), mock.patch(
            "routes.rag_control.append_evidence",
            return_value={"evidence_id": "e1"},
        ) as append:
            response = self.client.post(
                "/api/rag/runs/r1/evidence",
                json={"claim": "c"},
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 201)
        append.assert_called_once_with("r1", {"claim": "c"})
        with self._worker_env(), mock.patch(
            "routes.rag_control.idempotent_execute",
            side_effect=IdempotencyConflict("conflict"),
        ):
            response = self.client.post(
                "/api/rag/runs/r1/evidence",
                json={"claim": "c"},
                headers={**self._worker(), "Idempotency-Key": "k1"},
            )
        self.assertEqual(response.status_code, 409)
        with self._worker_env(), mock.patch(
            "routes.rag_control.append_evidence",
            side_effect=LedgerError("run not found"),
        ):
            response = self.client.post(
                "/api/rag/runs/r1/evidence",
                json={"claim": "c"},
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 404)

    def test_artifact_append_results_and_errors(self) -> None:
        with self._worker_env(), mock.patch(
            "routes.rag_control.append_artifact",
            return_value={"artifact_id": "a1"},
        ) as append:
            response = self.client.post(
                "/api/rag/runs/r1/artifacts",
                json={"kind": "table"},
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 201)
        append.assert_called_once_with("r1", {"kind": "table"})
        with self._worker_env(), mock.patch(
            "routes.rag_control.idempotent_execute",
            side_effect=IdempotencyInProgress("in progress"),
        ):
            response = self.client.post(
                "/api/rag/runs/r1/artifacts",
                json={"kind": "table"},
                headers={**self._worker(), "Idempotency-Key": "k1"},
            )
        self.assertEqual(response.status_code, 409)
        with self._worker_env(), mock.patch(
            "routes.rag_control.append_artifact",
            side_effect=LedgerError("bad artifact"),
        ):
            response = self.client.post(
                "/api/rag/runs/r1/artifacts",
                json={"kind": "table"},
                headers=self._worker(),
            )
        self.assertEqual(response.status_code, 400)

    def test_rag_query_multi_and_gateway_errors(self) -> None:
        self._login(user_id="alice", workspace_id="ws1")
        with mock.patch(
            "routes.rag_control.multi_query",
            return_value={"groups": [], "partial": False},
        ) as multi:
            response = self.client.post(
                "/api/rag/query",
                json={
                    "capability": "multi_search",
                    "rag_ids": ["code"],
                    "query": "q",
                    "top_k": 3,
                },
            )
        self.assertEqual(response.status_code, 200)
        multi.assert_called_once_with(
            rag_ids=["code"],
            library_id="",
            query_text="q",
            top_k=3,
            timeout=30,
            created_by="alice",
            workspace_id="ws1",
        )
        with mock.patch(
            "routes.rag_control.gateway_query",
            return_value={"run_id": "q1", "results": []},
        ) as gateway:
            response = self.client.post(
                "/api/rag/query",
                json={
                    "capability": "code_search",
                    "library_id": "lib",
                    "query": "q",
                    "filters": {"k": "v"},
                },
            )
        self.assertEqual(response.status_code, 200)
        gateway.assert_called_once_with(
            capability="code_search",
            library_id="lib",
            query_text="q",
            top_k=10,
            timeout=30,
            filters={"k": "v"},
        )
        with mock.patch(
            "routes.rag_control.gateway_query",
            side_effect=GatewayError("bad capability"),
        ):
            response = self.client.post(
                "/api/rag/query", json={"capability": "nope", "query": "q"}
            )
        self.assertEqual(response.status_code, 400)

    def test_multi_adjudication_and_conflict_map_errors(self) -> None:
        self._login(user_id="reviewer")
        multi = {"workspace_id": "ws"}
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.add_adjudication",
                 return_value={"adjudication_id": "adj1"},
             ) as adjudicate, \
             mock.patch("routes.rag_control.complete_assignment") as done:
            response = self.client.post(
                "/api/rag/multi/m1/adjudications",
                json={"rag_id": "code", "decision": "accept", "note": "ok"},
            )
        self.assertEqual(response.status_code, 201)
        adjudicate.assert_called_once_with(
            multi_run_id="m1",
            rag_id="code",
            decision="accept",
            note="ok",
            decided_by="reviewer",
        )
        done.assert_called_once_with(
            multi_run_id="m1", rag_id="code", reviewer_user_id="reviewer"
        )
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.add_adjudication",
                 side_effect=AdjudicationError("finalized"),
             ):
            response = self.client.post(
                "/api/rag/multi/m1/adjudications",
                json={"rag_id": "code", "decision": "accept"},
            )
        self.assertEqual(response.status_code, 409)
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.add_adjudication",
                 side_effect=AdjudicationError("unknown rag"),
             ), \
             mock.patch("routes.rag_control.complete_assignment"):
            response = self.client.post(
                "/api/rag/multi/m1/adjudications",
                json={"rag_id": "code", "decision": "accept"},
            )
        self.assertEqual(response.status_code, 400)
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.add_conflict",
                 return_value={"conflict_id": "c1"},
             ) as conflict:
            response = self.client.post(
                "/api/rag/multi/m1/conflicts",
                json={"rag_id": "code", "note": "disagree"},
            )
        self.assertEqual(response.status_code, 201)
        conflict.assert_called_once_with(
            multi_run_id="m1", rag_id="code", note="disagree", flagged_by="reviewer"
        )
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.add_conflict",
                 side_effect=AdjudicationError("finalized"),
             ):
            response = self.client.post(
                "/api/rag/multi/m1/conflicts", json={"rag_id": "code"}
            )
        self.assertEqual(response.status_code, 409)

    def test_assignments_and_finalize_map_errors(self) -> None:
        self._login(user_id="owner")
        multi = {"workspace_id": "ws"}
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.assign",
                 return_value={"assignment_id": "a1"},
             ) as assign:
            response = self.client.post(
                "/api/rag/multi/m1/assignments",
                json={"rag_id": "code", "reviewer_user_id": "r1"},
            )
        self.assertEqual(response.status_code, 201)
        assign.assert_called_once_with(
            multi_run_id="m1",
            rag_id="code",
            reviewer_user_id="r1",
            assigned_by="owner",
        )
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.assign",
                 side_effect=AssignmentError("finalized"),
             ):
            response = self.client.post(
                "/api/rag/multi/m1/assignments",
                json={"rag_id": "code", "reviewer_user_id": "r1"},
            )
        self.assertEqual(response.status_code, 409)
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.assign",
                 side_effect=AssignmentError("reviewer not found"),
             ):
            response = self.client.post(
                "/api/rag/multi/m1/assignments",
                json={"rag_id": "code", "reviewer_user_id": "r1"},
            )
        self.assertEqual(response.status_code, 400)
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.finalize",
                 return_value={"finalization_id": "f1"},
             ) as finalize:
            response = self.client.post(
                "/api/rag/multi/m1/finalize",
                json={"decision": "accepted", "note": "done"},
            )
        self.assertEqual(response.status_code, 201)
        finalize.assert_called_once_with(
            multi_run_id="m1",
            decision="accepted",
            note="done",
            finalized_by="owner",
        )
        with mock.patch("routes.rag_control.get_multi", return_value=multi), \
             mock.patch("routes.rag_control.authorize", return_value=True), \
             mock.patch(
                 "routes.rag_control.finalize",
                 side_effect=FinalizationError("quorum not met"),
             ):
            response = self.client.post(
                "/api/rag/multi/m1/finalize", json={"decision": "accepted"}
            )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
