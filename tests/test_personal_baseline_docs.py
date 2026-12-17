"""Personal baseline README / architecture / completion review checks."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


class PersonalBaselineDocsTest(unittest.TestCase):
    def test_readme_links_baseline_review_and_diagram(self):
        for name in ("README.md", "README.zh-CN.md"):
            text = Path(name).read_text(encoding="utf-8")
            self.assertIn("personal-baseline-2026-12-18", text, name)
            self.assertIn("personal-baseline-architecture.svg", text, name)
            self.assertIn("Personal-Baseline-Completion-Review.md", text, name)

    def test_completion_review_is_explicit_about_wiring_gaps(self):
        text = Path("docs/audits/Personal-Baseline-Completion-Review.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("没有全部完成", text)
        self.assertIn("尚未接线", text)
        self.assertIn("Orchestrator", text)
        self.assertIn("Pseudonymizer", text)
        self.assertIn("真实 PostgreSQL", text)

    def test_architecture_svg_is_valid_and_marks_protocol_gaps(self):
        path = Path("docs/architecture/assets/personal-baseline-architecture.svg")
        root = ET.parse(path).getroot()
        text = path.read_text(encoding="utf-8")
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("Personal Owner / Maintainer", text)
        self.assertIn("post-baseline gap", text)
        self.assertIn("PostgreSQL", text)

    def test_plan_and_architecture_index_link_review(self):
        plan = Path("docs/plans/2026-12-17-personal-edition-baseline-plan.md").read_text(
            encoding="utf-8"
        )
        index = Path("docs/architecture/README.md").read_text(encoding="utf-8")
        self.assertIn("Personal-Baseline-Completion-Review.md", plan)
        self.assertIn("Personal-Baseline-Completion-Review.md", index)


if __name__ == "__main__":
    unittest.main()
