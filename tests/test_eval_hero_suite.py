"""Validate the complete eval/hero golden-case catalog."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.run_code_workbench_hero_case import run_case as run_hero_case
from scripts.run_code_workbench_parameter_case import run_case as run_parameter_case

HERO_DIR = Path("eval/hero")


class EvalHeroSuiteTest(unittest.TestCase):
    def test_catalog_has_at_least_ten_unique_cases(self):
        cases = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(HERO_DIR.glob("*.json"))]
        self.assertGreaterEqual(len(cases), 10)
        ids = [str(case.get("id") or "") for case in cases]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(ids))

    def test_all_cases_validate(self):
        cases = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(HERO_DIR.glob("*.json"))]
        for case in cases:
            with self.subTest(case=case.get("id")):
                if "bad_proposal" in case and "good_proposal" in case:
                    calls = []

                    def fake_runner(proposal, **kwargs):
                        calls.append(Path(proposal).read_text(encoding="utf-8"))
                        return {"status": "failed" if len(calls) == 1 else "passed", "exit_code": 1}

                    report = run_hero_case(case, runner=fake_runner)
                    self.assertEqual(report["results"]["bad_proposal"]["status"], "failed")
                    self.assertEqual(report["results"]["good_proposal"]["status"], "passed")
                else:
                    report = run_parameter_case(case)
                    self.assertTrue(all(report["matches"].values()), report["matches"])


if __name__ == "__main__":
    unittest.main()
