"""P2.2 Personal Owner / Maintainer UI copy checks."""

from __future__ import annotations

import unittest
from pathlib import Path


class PersonalUiCopyTest(unittest.TestCase):
    def test_identity_is_visible_on_entry_and_login(self):
        index = Path("frontend/index.html").read_text(encoding="utf-8")
        login = Path("frontend/login.html").read_text(encoding="utf-8")
        self.assertIn("Personal Owner / Maintainer", index)
        self.assertIn("不是 Enterprise", index)
        self.assertIn("Personal Owner / Maintainer", login)
        self.assertIn("不是 Enterprise", login)

    def test_code_workbench_copy_explains_local_role(self):
        code = Path("frontend/code.html").read_text(encoding="utf-8")
        self.assertIn("Code Workbench", code)
        self.assertIn("Personal Owner / Maintainer", code)
        self.assertIn("不是 Enterprise", code)
        self.assertIn("代码实现提案", code)
        self.assertIn("origin", code)
        self.assertIn("unresolved", code)


if __name__ == "__main__":
    unittest.main()
