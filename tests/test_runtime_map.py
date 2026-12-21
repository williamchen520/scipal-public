"""Runtime map aggregation tests."""

from __future__ import annotations

import unittest

from scripts.build_runtime_map import aggregate


class RuntimeMapTests(unittest.TestCase):
    def test_route_and_tool_counts(self) -> None:
        events = [
            {"kind": "route", "route": "/api/health", "method": "GET", "status": 200, "duration_ms": 10},
            {"kind": "route", "route": "/api/health", "method": "GET", "status": 500, "duration_ms": 30},
            {"kind": "tool", "route": "/api/search", "status": 200, "duration_ms": 20},
            {"kind": "service", "name": "papers.build_paper", "status": "ok", "duration_ms": 5},
        ]
        flow = {"routes": [{"rule": "/api/health", "method": "GET", "service_modules": ["services.health"], "confidence": "direct-import"}]}
        model = aggregate(events, flow, {"stats": {"bindings": 3}})
        self.assertEqual(model["stats"]["events"], 4)
        self.assertEqual(model["stats"]["routes_observed"], 1)
        self.assertEqual(model["routes"][0]["observed"], 2)
        self.assertEqual(model["routes"][0]["errors"], 1)
        self.assertEqual(model["tools"][0]["observed"], 1)
        self.assertEqual(model["spans"][0]["observed"], 1)

    def test_unobserved_route_is_listed(self) -> None:
        flow = {"routes": [{"rule": "/never", "method": "GET"}]}
        model = aggregate([], flow, {})
        self.assertEqual(model["stats"]["routes_unobserved"], 1)
        self.assertEqual(model["unobserved_route_sample"][0]["rule"], "/never")

    def test_runtime_call_edges_join_route_and_span_by_trace(self) -> None:
        events = [
            {"kind": "route", "trace_id": "t1", "route": "/api/health", "method": "GET", "status": 200},
            {"kind": "service", "trace_id": "t1", "name": "papers.build_paper", "status": "ok"},
            {
                "kind": "db", "trace_id": "t1", "name": "db.sql", "status": "ok",
                "attributes": {"operation": "SELECT", "statement": "SELECT 1"},
            },
            {"kind": "route", "trace_id": "t2", "route": "/api/health", "method": "GET", "status": 200},
        ]
        model = aggregate(events, {}, {})
        calls = model["runtime_calls"]
        self.assertEqual(model["stats"]["runtime_calls"], 2)
        self.assertEqual(calls[0]["from"]["rule"], "/api/health")
        self.assertEqual(calls[0]["to"]["kind"], "db")
        self.assertEqual(calls[0]["to"]["operation"], "SELECT")
        self.assertEqual(calls[0]["observed_count"], 1)


if __name__ == "__main__":
    unittest.main()
