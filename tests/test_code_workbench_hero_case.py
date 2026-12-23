"""Code workbench hero-case regression tests."""
from __future__ import annotations

import unittest

from scripts.run_code_workbench_hero_case import run_case


class CodeWorkbenchHeroCaseTests(unittest.TestCase):
    def test_case_has_bad_and_good_proposals(self):
        from pathlib import Path
        import json

        case = json.loads(Path("eval/hero/code_workbench_hero.json").read_text(encoding="utf-8"))
        self.assertEqual(case["test_module"], "test_mathmod")
        self.assertIn("def add", case["bad_proposal"]["files"][0]["content"])
        self.assertNotIn("def sub", case["bad_proposal"]["files"][0]["content"])
        self.assertIn("def sub", case["good_proposal"]["files"][0]["content"])

    def test_runner_produces_both_results(self):
        import json
        from pathlib import Path

        case = json.loads(Path("eval/hero/code_workbench_hero.json").read_text(encoding="utf-8"))
        calls = []

        def fake_runner(proposal, **kwargs):
            calls.append(Path(proposal).read_text(encoding="utf-8"))
            return {"status": "failed" if len(calls) == 1 else "passed", "exit_code": 1}

        report = run_case(case, runner=fake_runner)
        self.assertEqual(report["results"]["bad_proposal"]["status"], "failed")
        self.assertEqual(report["results"]["good_proposal"]["status"], "passed")
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
