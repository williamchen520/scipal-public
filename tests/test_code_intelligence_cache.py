"""C11 incremental parse and Code Intelligence cache tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from code_rag.index_cache import CodeIntelligenceCache


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class CodeIntelligenceCacheTest(unittest.TestCase):
    def _sample(self, root: Path) -> None:
        _write(root, "pyproject.toml", "[project]\nname = 'bio-demo'\nversion = '1.0.0'\n")
        _write(root, "src/bio_demo/__init__.py", "__all__ = ['run']\n")
        _write(root, "src/bio_demo/core.py", "def run():\n    return 1\n")
        _write(root, "tests/test_core.py", "def test_run():\n    assert True\n")

    def test_content_fingerprint_invalidates_and_reuses_parse_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._sample(root)
            cache = CodeIntelligenceCache()
            first = cache.get(root, snapshot_id="snap_1", commit="abc")
            second = cache.get(root, snapshot_id="snap_1", commit="abc")
            self.assertIs(first, second)
            self.assertGreater(cache.parse_cache.misses, 0)
            hits_before = cache.parse_cache.hits
            _write(root, "src/bio_demo/core.py", "def run():\n    return 2\n")
            third = cache.get(root, snapshot_id="snap_1", commit="abc")
            self.assertIsNot(first, third)
            self.assertGreater(cache.parse_cache.hits, hits_before)

    def test_context_cache_uses_snapshot_and_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._sample(root)
            cache = CodeIntelligenceCache()
            tools = cache.get(root, snapshot_id="snap_1", commit="abc")
            first = cache.context(tools, ["run"], budget_tokens=100)
            second = cache.context(tools, ["run"], budget_tokens=100)
            other = cache.context(tools, ["run"], budget_tokens=50)
            self.assertIs(first, second)
            self.assertIsNot(first, other)
            self.assertEqual(first["snapshot_id"], "snap_1")


if __name__ == "__main__":
    unittest.main()
