"""S9 Phase 1 agent task API helpers."""

from __future__ import annotations

import unittest

from routes.agent_tasks import MODES, TYPES, _row


class AgentTaskHelpersTests(unittest.TestCase):
    def test_modes_and_types(self) -> None:
        self.assertIn("research", MODES)
        self.assertIn("engineering", MODES)
        self.assertIn("paper_analysis", TYPES)
        self.assertEqual(
            TYPES,
            {
                "paper_analysis",
                "code_rag",
                "hypothesis_collect",
                "plugin_run",
                "plugin_dag",
                "bio_code_author",
                "agent_loop",
                "agent_async",
                "agent_async_result",
            },
        )
        self.assertNotIn("literature_review", TYPES)
        self.assertNotIn("evidence_check", TYPES)

    def test_row_decodes_json(self) -> None:
        row = _row({"task_id": "t1", "input_json": '{"paper_id":"p1"}', "result_json": None})
        self.assertEqual(row["input"], {"paper_id": "p1"})
        self.assertEqual(row["result"], {})
        self.assertNotIn("input_json", row)


if __name__ == "__main__":
    unittest.main()
