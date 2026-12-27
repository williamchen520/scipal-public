"""M0 plugin infrastructure tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from services.plugins import (
    ManifestError,
    PluginExecutionError,
    PluginNotFound,
    PluginRegistry,
    PluginRunner,
)
from services.observability.execution_metrics import execution_metrics, reset_execution_metrics
from services.runtime.decision_trace import (
    DecisionTraceBuilder,
    DecisionTraceError,
    render_summary,
    validate_decision_trace,
)


class PluginInfraTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = Path(self.tmp.name) / "plugin_runs.jsonl"

    def test_registry_lists_echo(self) -> None:
        registry = PluginRegistry().load()
        ids = [item["id"] for item in registry.list_plugins()]
        self.assertIn("echo", ids)
        self.assertEqual(registry.get("echo").port, "echo")

    def test_runner_echo_and_log(self) -> None:
        runner = PluginRunner(PluginRegistry().load(), run_log=self.log)
        run = runner.run("echo", {"text": "hello"}, dataset_hash="sha256:demo", seed=1)
        self.assertEqual(run.output, {"echo": "hello", "length": 5})
        self.assertIsNone(run.error)
        rows = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["plugin_id"], "echo")
        self.assertEqual(rows[0]["dataset_hash"], "sha256:demo")
        self.assertEqual(validate_decision_trace(run.decision_trace), [])

    def test_runner_records_execution_metric(self) -> None:
        reset_execution_metrics()
        runner = PluginRunner(PluginRegistry().load(), run_log=self.log)
        runner.run("echo", {"text": "hello"})
        metrics = execution_metrics()
        self.assertEqual(metrics["total"], 1)
        self.assertEqual(metrics["by_kind"]["plugin"], 1)
        self.assertEqual(metrics["succeeded"], 1)
    def test_invalid_input_is_recorded(self) -> None:
        runner = PluginRunner(PluginRegistry().load(), run_log=self.log)
        with self.assertRaises(PluginExecutionError):
            runner.run("echo", {"wrong": "field"})
        row = json.loads(self.log.read_text(encoding="utf-8").strip())
        self.assertIn("schema", row["error"])
        self.assertIsNone(row["output"])

    def test_unknown_plugin(self) -> None:
        with self.assertRaises(PluginNotFound):
            PluginRegistry().load().get("no-such-plugin")

    def test_missing_plugins_dir(self) -> None:
        with self.assertRaises(ManifestError):
            PluginRegistry(Path(self.tmp.name) / "nope").load()

    def test_manifest_requires_entrypoint_and_license(self) -> None:
        registry = PluginRegistry().load()
        manifest = registry.get("echo")
        self.assertTrue(manifest.entrypoint.endswith(":EchoPlugin"))
        self.assertEqual(manifest.license, "AGPL-3.0-only")

    def test_plugin_manifests_declare_effects(self) -> None:
        registry = PluginRegistry().load()
        for summary in registry.list_plugins():
            self.assertNotEqual(summary["effect_class"], "unknown", summary["id"])
            self.assertIn("idempotency_support", summary)
            self.assertIn("cancel_semantics", summary)


class DecisionTraceTests(unittest.TestCase):
    def test_builder_records_tool_and_parameter_sources(self):
        builder = DecisionTraceBuilder(
            trace_id="trace_1", task_id="task_1", run_id="run_1",
            workspace_id="ws_1", stage="code",
        )
        builder.add_decision(
            "tool_selection", "echo", alternatives=("retriever-bm25",),
            reason="matched requested capability", source="orchestrator",
            evidence_refs=("E1",),
        )
        builder.add_parameter(
            "text", "hello", source="user_input", evidence_refs=("E1",),
        )
        builder.add_parameter(
            "api_key", "sk-" + "x" * 24, source="config", sensitive=True,
        )
        trace = builder.build().as_dict()
        errors = validate_decision_trace(trace)
        self.assertEqual(errors, [])
        self.assertTrue(trace["digest"].startswith("sha256:"))
        self.assertEqual(len(trace["steps"]), 3)
        self.assertEqual(trace["steps"][0]["decision_type"], "tool_selection")
        self.assertEqual(trace["steps"][1]["parameters"]["text"], "hello")
        self.assertEqual(trace["steps"][2]["parameters"]["api_key"], "[REDACTED]")
        summary = render_summary(trace)
        self.assertIn("trace_1", summary)
        self.assertIn("tool_selection", summary)

    def test_trace_validation_rejects_tampering_and_invalid_decisions(self):
        trace = DecisionTraceBuilder(trace_id="trace_1").build().as_dict()
        self.assertEqual(validate_decision_trace(trace), [])
        trace["steps"].append({"step_id": "x", "decision_type": "bogus", "selected": "x"})
        self.assertTrue(any("decision_type" in error for error in validate_decision_trace(trace)))
        with self.assertRaises(DecisionTraceError):
            DecisionTraceBuilder(trace_id="")
        with self.assertRaises(DecisionTraceError):
            DecisionTraceBuilder(trace_id="t").add_decision("bogus", "x")

    def test_digest_detects_modified_trace(self):
        trace = DecisionTraceBuilder(trace_id="trace_1").build().as_dict()
        trace["trace_id"] = "tampered"
        self.assertIn("digest mismatch", validate_decision_trace(trace))

    def test_checked_in_decision_trace_example_is_valid(self):
        trace = json.loads(
            Path("docs/examples/decision-trace.example.json").read_text(encoding="utf-8")
        )
        self.assertEqual(validate_decision_trace(trace), [])
        self.assertEqual(trace["trace_version"], "decision-trace/v1")


if __name__ == "__main__":
    unittest.main()
