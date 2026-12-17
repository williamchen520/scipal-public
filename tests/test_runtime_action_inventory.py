"""P0.21 runtime action inventory checks."""

from __future__ import annotations

import json
import unittest
from pathlib import Path


INVENTORY = Path("docs/architecture/runtime-action-inventory.json")
REQUIRED_FIELDS = {
    "name", "kind", "status", "entrypoint", "source_files", "effect_class",
    "idempotency_support", "idempotency_key_required", "receipt_schema",
    "cancel_semantics", "compensation_supported", "external_operation_id_field",
    "retry_policy", "notes",
}
EFFECT_CLASSES = {"read_only", "idempotent_write", "external_side_effect", "irreversible", "unknown"}
IDEMPOTENCY = {"none", "keyed", "provider", "unknown"}
CANCEL = {"unsupported", "best_effort", "supported", "unknown"}
RETRY = {"auto_by_error_class", "no_auto_retry_unknown", "never"}


class RuntimeActionInventoryTest(unittest.TestCase):
    def setUp(self):
        self.actions = json.loads(INVENTORY.read_text(encoding="utf-8"))["actions"]

    def test_required_fields_and_enum_values(self):
        for action_id, action in self.actions.items():
            with self.subTest(action=action_id):
                self.assertTrue(REQUIRED_FIELDS.issubset(action))
                self.assertIn(action["effect_class"], EFFECT_CLASSES)
                self.assertIn(action["idempotency_support"], IDEMPOTENCY)
                self.assertIn(action["cancel_semantics"], CANCEL)
                self.assertIn(action["retry_policy"], RETRY)
                self.assertIsInstance(action["receipt_schema"], dict)
                self.assertIsInstance(action["compensation_supported"], bool)

    def test_task_types_are_inventoried(self):
        task_types = {
            "paper_analysis", "code_rag", "hypothesis_collect",
            "plugin_run", "plugin_dag", "agent_loop", "agent_async",
            "agent_async_result",
        }
        for task_type in task_types:
            self.assertIn(f"agent.{task_type}", self.actions)

    def test_rejected_task_types_are_not_inventory_actions(self):
        inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
        self.assertEqual(
            set(inventory["rejected_task_types"]),
            {"literature_review", "evidence_check"},
        )
        for task_type in inventory["rejected_task_types"]:
            self.assertNotIn(f"agent.{task_type}", self.actions)

    def test_unknown_and_irreversible_never_auto_retry(self):
        for action_id, action in self.actions.items():
            if action["effect_class"] in {"unknown", "irreversible"}:
                self.assertIn(action["retry_policy"], {"no_auto_retry_unknown", "never"}, action_id)

    def test_unintegrated_wet_lab_actions_are_explicit(self):
        for action_id in ("external.eln", "external.lims", "external.wet_lab"):
            action = self.actions[action_id]
            self.assertEqual(action["status"], "not_integrated")
            self.assertEqual(action["effect_class"], "irreversible")
            self.assertEqual(action["retry_policy"], "never")

    def test_source_files_exist_when_declared(self):
        for action_id, action in self.actions.items():
            for path in action["source_files"]:
                self.assertTrue(Path(path).exists(), f"{action_id}: {path}")

    def test_plugin_actions_are_classified(self):
        for action_id, action in self.actions.items():
            if action["kind"] in {"plugin_port", "plugin"}:
                self.assertNotEqual(action["effect_class"], "unknown", action_id)


if __name__ == "__main__":
    unittest.main()
