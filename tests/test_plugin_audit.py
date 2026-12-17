"""P0.6 plugin audit verification."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from services.plugins import PluginRegistry, PluginRunner
from services.plugins.audit import plugin_audit_event
from services.plugins.contracts import PluginRun


class PluginAuditTest(unittest.TestCase):
    def test_two_plugins_emit_audit_events_without_secret(self):
        registry = PluginRegistry().load()
        events = []
        with tempfile.TemporaryDirectory() as tmp:
            runner = PluginRunner(
                registry, run_log=Path(tmp) / "runs.jsonl", audit_sink=events.append,
            )
            with mock.patch.dict(os.environ, {"SCIPAL_LLM_API_KEY": "sk-never-log"}):
                echo = runner.run("echo", {"text": "hello"})
                claim = runner.run(
                    "claim-verifier-rule",
                    {
                        "claim": {"claim_id": "c1", "text": "Drug improves outcome"},
                        "evidence": [{"evidence_id": "e1", "quote": "significantly improved"}],
                    },
                )
        self.assertEqual(len(events), 2)
        self.assertEqual({event.plugin_id for event in events}, {"echo", "claim-verifier-rule"})
        self.assertEqual({event.run_id for event in events}, {echo.run_id, claim.run_id})
        self.assertTrue(all(event.plugin_id and event.run_id for event in events))

    def test_model_binding_summary_is_audited_without_key(self):
        registry = PluginRegistry().load()
        run = PluginRun(
            run_id="run_lit", plugin_id="claim-verifier-nli",
            plugin_version="0.1.0", port="claim_verifier",
            dataset_hash="", seed=None, config={}, input={}, output={},
            latency_ms=1.0,
        )
        event = plugin_audit_event(run, registry.get("claim-verifier-nli"))
        self.assertEqual(event.metadata["model"]["provider"], "ollama")
        self.assertEqual(event.metadata["model"]["model"], "qwen2.5:3b")
        self.assertNotIn("api_key_ref", event.metadata["model"])
        self.assertNotIn("SCIPAL_LLM_API_KEY", json.dumps(event.metadata))

    def test_evidence_refs_are_part_of_audit_metadata(self):
        registry = PluginRegistry().load()
        with tempfile.TemporaryDirectory() as tmp:
            runner = PluginRunner(registry, run_log=Path(tmp) / "runs.jsonl")
            run = runner.run("echo", {"text": "hello"})
        event = plugin_audit_event(
            run, registry.get("echo"), evidence_refs=["ev_1", "ev_2"],
        )
        self.assertEqual(event.metadata["evidence_refs"], ["ev_1", "ev_2"])


if __name__ == "__main__":
    unittest.main()
