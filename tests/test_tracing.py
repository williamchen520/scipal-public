"""Boundary tracing tests."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask

from services.observability.tracing import register_tracing, span
from services.observability.execution_metrics import (
    evaluate_slos,
    execution_alerts,
    execution_metrics,
    record_execution,
    reset_execution_metrics,
)


class TracingTests(unittest.TestCase):
    def test_route_event_is_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "runtime.jsonl"
            app = Flask(__name__)
            register_tracing(app)

            @app.get("/ping")
            def ping():
                return {"ok": True}

            with mock.patch.dict(os.environ, {"SCIPAL_CODEGRAPH_TRACE": str(target)}):
                response = app.test_client().get("/ping")
            self.assertEqual(response.status_code, 200)
            rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(rows[0]["kind"], "route")
            self.assertEqual(rows[0]["route"], "/ping")
            self.assertEqual(rows[0]["status"], 200)

    def test_span_event_is_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "runtime.jsonl"
            with mock.patch.dict(os.environ, {"SCIPAL_CODEGRAPH_TRACE": str(target)}):
                with span("papers.build_paper", "service"):
                    pass
            rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(rows[0]["kind"], "service")
            self.assertEqual(rows[0]["name"], "papers.build_paper")
            self.assertEqual(rows[0]["status"], "ok")

    def test_nested_span_has_parent_span_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "runtime.jsonl"
            with mock.patch.dict(os.environ, {"SCIPAL_CODEGRAPH_TRACE": str(target)}):
                with span("outer", "service"):
                    with span("inner", "db"):
                        pass
            rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
        by_name = {row["name"]: row for row in rows}
        self.assertIsNone(by_name["outer"]["parent_span_id"])
        self.assertEqual(by_name["inner"]["parent_span_id"], by_name["outer"]["span_id"])

    def test_route_span_is_parent_of_service_span(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "runtime.jsonl"
            app = Flask(__name__)
            register_tracing(app)

            @app.get("/trace-parent")
            def traced():
                with span("service.call", "service"):
                    return {"ok": True}

            with mock.patch.dict(os.environ, {"SCIPAL_CODEGRAPH_TRACE": str(target)}):
                response = app.test_client().get("/trace-parent")
            self.assertEqual(response.status_code, 200)
            rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
            route = next(row for row in rows if row["kind"] == "route")
            service = next(row for row in rows if row["name"] == "service.call")
            self.assertEqual(service["parent_span_id"], route["span_id"])

    def test_span_carries_task_and_run_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "runtime.jsonl"
            with mock.patch.dict(os.environ, {"SCIPAL_CODEGRAPH_TRACE": str(target)}):
                with span("task.step", "task", task_id="task_1", run_id="run_1"):
                    pass
            row = json.loads(target.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(row["task_id"], "task_1")
        self.assertEqual(row["run_id"], "run_1")


class ExecutionMetricsTests(unittest.TestCase):
    def setUp(self):
        reset_execution_metrics()

    def test_execution_metrics_and_jsonl_include_trace_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            metrics_path = Path(tmp) / "execution.jsonl"
            with mock.patch.dict(os.environ, {"SCIPAL_EXECUTION_METRICS_PATH": str(metrics_path)}, clear=False):
                with mock.patch(
                    "services.observability.execution_metrics.current_trace_id",
                    return_value="trace_1",
                ):
                    record_execution(
                        kind="plugin", status="succeeded", duration_ms=10,
                        task_id="task_1", run_id="run_1", plugin_id="echo",
                        resource={"cpu_seconds": 2.5},
                    )
                record_execution(kind="plugin", status="failed", duration_ms=50)
            row = json.loads(metrics_path.read_text(encoding="utf-8").splitlines()[0])
        metrics = execution_metrics()
        self.assertEqual(metrics["total"], 2)
        self.assertEqual(metrics["succeeded"], 1)
        self.assertEqual(metrics["failed"], 1)
        self.assertEqual(metrics["by_kind"]["plugin"], 2)
        self.assertEqual(metrics["resources"]["cpu_seconds"], 2.5)
        self.assertEqual(row["trace_id"], "trace_1")
        self.assertEqual(row["plugin_id"], "echo")

    def test_slo_breach_produces_execution_alert(self):
        record_execution(kind="plugin", status="failed", duration_ms=100)
        with mock.patch.dict(
            os.environ,
            {
                "SCIPAL_SLO_EXECUTION_SUCCESS_RATE": "0.99",
                "SCIPAL_SLO_EXECUTION_P95_MS": "50",
            },
            clear=False,
        ):
            slos = evaluate_slos()
            alerts = execution_alerts()
        self.assertTrue(any(not item["ok"] for item in slos))
        self.assertTrue(any(item["rule"] == "execution_slo" for item in alerts))


if __name__ == "__main__":
    unittest.main()
