"""P2.3 Personal runbook coverage checks."""

from __future__ import annotations

import unittest
from pathlib import Path


class PersonalRunbookTest(unittest.TestCase):
    def test_runbook_covers_self_service_topics(self):
        text = Path("docs/ops/Personal-Runbook.md").read_text(encoding="utf-8")
        for term in (
            "## 1. 启动", "## 2. 升级", "## 3. 回退",
            "## 4. 模型与插件配置", "## 5. 备份与恢复",
            "## 6. 常见故障",
            "python api_server.py",
            "scripts/personal_backup.py",
            "scripts/check_plugins.py",
            "scripts/code_freshness.py",
        ):
            self.assertIn(term, text)
        self.assertNotIn("python api_server_factory.py", text)

    def test_main_runbook_links_personal_runbook(self):
        text = Path("docs/RUNBOOK.md").read_text(encoding="utf-8")
        self.assertIn("ops/Personal-Runbook.md", text)


if __name__ == "__main__":
    unittest.main()
