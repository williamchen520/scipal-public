"""7D: runtime assets and import contracts."""

from __future__ import annotations

import json
import unittest
from pathlib import Path


class RuntimeDependencyTests(unittest.TestCase):
    def test_online_downloader_import_path_exists(self) -> None:
        from build_db.pg_v2_import_xml import parse_jats_xml

        self.assertTrue(callable(parse_jats_xml))

    def test_models_lock_has_revisions(self) -> None:
        data = json.loads(Path("models.lock.json").read_text(encoding="utf-8"))
        models = data["models"]
        self.assertGreaterEqual(len(models), 3)
        for model in models:
            self.assertRegex(model["revision"], r"^[0-9a-f]{40}$")

    def test_code_model_is_relative(self) -> None:
        text = Path("code_rag/index.py").read_text(encoding="utf-8")
        paths = Path("config/paths.py").read_text(encoding="utf-8")
        self.assertNotIn("G:/models", text)
        self.assertIn("CODE_EMBEDDING_MODEL", text)
        self.assertIn("models/bge-small-zh-v1.5", paths)


if __name__ == "__main__":
    unittest.main()
