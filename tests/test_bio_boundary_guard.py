"""Bio boundary guard must stop the four escape routes."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.bio_boundary_guard import ROOT, scan_tree


def _tree(files: dict[str, str]) -> Path:
    root = Path(tempfile.mkdtemp())
    bio = root / "agent_plugins" / "bio"
    bio.mkdir(parents=True)
    for name, content in files.items():
        (bio / name).write_text(content, encoding="utf-8")
    return root


class BioBoundaryTest(unittest.TestCase):
    def test_allowed_sdk_imports(self):
        root = _tree({"ok.py": "from agent_plugins._sdk.contracts import BioInput\nimport json\n"})
        self.assertEqual(scan_tree(root), [])

    def test_blocked_core_import(self):
        root = _tree({"bad.py": "from services.arbitration import service\n"})
        codes = [item.code for item in scan_tree(root)]
        self.assertIn("BIO002", codes)

    def test_raw_sql(self):
        root = _tree({"bad.py": 'SQL = "SELECT * FROM claims.claim_cards"\n'})
        codes = [item.code for item in scan_tree(root)]
        self.assertIn("BIO004", codes)

    def test_custom_retry(self):
        root = _tree({"bad.py": "def retry_call():\n    pass\n"})
        codes = [item.code for item in scan_tree(root)]
        self.assertIn("BIO005", codes)

    def test_direct_domain_call(self):
        root = _tree({"bad.py": "ensure_case({'id': 'x'})\n"})
        codes = [item.code for item in scan_tree(root)]
        self.assertIn("BIO006", codes)

    def test_comment_is_not_exempt_but_ignored(self):
        root = _tree({"ok.py": "# from services.arbitration import service\n"})
        self.assertEqual(scan_tree(root), [])

    def test_repo_bio_tree_is_clean(self):
        self.assertEqual(scan_tree(ROOT), [])


if __name__ == "__main__":
    unittest.main()
