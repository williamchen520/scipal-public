from __future__ import annotations

import unittest

from services.runtime.parameter_memory import (
    ParameterMemoryError,
    ParameterMemoryRegistry,
    parameter_memory_hints,
)


class FakeStore:
    def __init__(self):
        self.records = {}

    def save(self, record):
        self.records[(record["workspace_id"], record["memory_id"])] = dict(record)
        return dict(record)

    def query(self, workspace_id, **filters):
        rows = [
            dict(record)
            for (workspace, _), record in self.records.items()
            if workspace == workspace_id
        ]
        for field in ("tool_id", "parameter_name", "dataset_id", "outcome"):
            value = filters.get(field)
            if value:
                rows = [row for row in rows if row.get(field) == value]
        if not filters.get("include_invalid"):
            rows = [row for row in rows if row.get("status") == "active"]
        return rows[: int(filters.get("limit") or 50)]

    def invalidate(self, workspace_id, memory_id, reason, actor="system"):
        record = self.records[(workspace_id, memory_id)]
        record["status"] = "invalidated"
        record["reason"] = reason
        return dict(record)

    def expire(self, workspace_id, memory_id, reason, actor="system"):
        record = self.records[(workspace_id, memory_id)]
        record["status"] = "expired"
        record["reason"] = reason
        return dict(record)

    def expire_due(self, now, actor, limit=100):
        due = [
            record for record in self.records.values()
            if record.get("status") == "active" and record.get("expires_at")
            and record["expires_at"] <= now
        ]
        due.sort(key=lambda record: record["expires_at"])
        return [
            self.expire(
                record["workspace_id"], record["memory_id"],
                "expired by sweeper", actor,
            )
            for record in due[:limit]
        ]


class ParameterMemoryTest(unittest.TestCase):
    def _registry(self):
        return ParameterMemoryRegistry(FakeStore())

    def _record(self, registry, **overrides):
        payload = {
            "tool_id": "scanpy.qc",
            "tool_version": "1.0.0",
            "parameter_name": "min_genes",
            "value": 200,
            "dataset_id": "pbmc3k",
            "outcome": "success",
            "evidence_refs": [{"id": "e1"}],
            "conditions": {"dataset": "pbmc3k"},
        }
        payload.update(overrides)
        return registry.record("ws_1", "owner", payload)

    def test_record_and_query_parameter_outcome(self):
        registry = self._registry()
        row = self._record(registry)
        self.assertTrue(row["memory_id"].startswith("mem_"))
        self.assertEqual(row["value"], 200)
        self.assertEqual(row["evidence_refs"], [{"id": "e1"}])
        rows = registry.query(
            "ws_1", tool_id="scanpy.qc", parameter_name="min_genes",
            dataset_id="pbmc3k", outcome="success",
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["memory_id"], row["memory_id"])

    def test_invalidate_hides_parameter_memory(self):
        registry = self._registry()
        row = self._record(registry)
        invalid = registry.invalidate("ws_1", row["memory_id"], "dataset changed", "owner")
        self.assertEqual(invalid["status"], "invalidated")
        self.assertEqual(registry.query("ws_1"), [])
        self.assertEqual(len(registry.query("ws_1", include_invalid=True)), 1)

    def test_invalid_outcome_and_missing_fields_are_rejected(self):
        registry = self._registry()
        with self.assertRaises(ParameterMemoryError) as ctx:
            self._record(registry, outcome="maybe")
        self.assertEqual(ctx.exception.code, "invalid_outcome")
        with self.assertRaises(ParameterMemoryError):
            self._record(registry, parameter_name="")

    def test_planning_hints_include_active_matching_parameters(self):
        registry = self._registry()
        row = self._record(registry, parameter_name="min_genes", value=200)
        hints = parameter_memory_hints(
            "ws_1", "scanpy.qc", "pbmc3k", ["min_genes", "missing"],
            registry=registry,
        )
        self.assertEqual(len(hints), 1)
        self.assertEqual(hints[0]["parameter_name"], "min_genes")
        self.assertEqual(hints[0]["memories"][0]["memory_id"], row["memory_id"])
        self.assertEqual(hints[0]["memories"][0]["value"], 200)
        self.assertEqual(hints[0]["memories"][0]["dataset_id"], "pbmc3k")

    def test_expire_marks_parameter_memory(self):
        registry = self._registry()
        row = self._record(registry)
        expired = registry.expire("ws_1", row["memory_id"], "ttl elapsed", "owner")
        self.assertEqual(expired["status"], "expired")
        self.assertEqual(registry.query("ws_1"), [])
        self.assertEqual(
            registry.query("ws_1", include_invalid=True)[0]["status"],
            "expired",
        )

    def test_planning_hints_filter_and_sort(self):
        registry = self._registry()
        self._record(registry, memory_id="mem_ok", outcome="success")
        self._record(registry, memory_id="mem_bad", outcome="failure")
        hints = parameter_memory_hints(
            "ws_1", "scanpy.qc", "pbmc3k", ["min_genes"],
            registry=registry, outcome="failure",
        )
        self.assertEqual(hints[0]["memories"][0]["memory_id"], "mem_bad")
        hints = parameter_memory_hints(
            "ws_1", "scanpy.qc", "pbmc3k", ["min_genes"],
            registry=registry, sort_by="outcome", order="asc",
        )
        self.assertEqual(
            [item["outcome"] for item in hints[0]["memories"]],
            ["failure", "success"],
        )
        with self.assertRaises(ParameterMemoryError) as ctx:
            parameter_memory_hints(
                "ws_1", "scanpy.qc", "pbmc3k", ["min_genes"],
                registry=registry, sort_by="value",
            )
        self.assertEqual(ctx.exception.code, "invalid_sort")

    def test_sweep_expired_marks_due_memory(self):
        registry = self._registry()
        due = self._record(
            registry, memory_id="mem_due", expires_at="2000-01-01T00:00:00+00:00",
        )
        future = self._record(
            registry, memory_id="mem_future", expires_at="2999-01-01T00:00:00+00:00",
        )
        swept = registry.sweep_expired(actor="sweeper")
        self.assertEqual([item["memory_id"] for item in swept], [due["memory_id"]])
        self.assertEqual(
            registry.store.records[("ws_1", due["memory_id"])]["status"], "expired",
        )
        self.assertEqual(
            registry.store.records[("ws_1", future["memory_id"])]["status"], "active",
        )


if __name__ == "__main__":
    unittest.main()
