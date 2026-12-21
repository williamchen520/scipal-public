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


if __name__ == "__main__":
    unittest.main()
