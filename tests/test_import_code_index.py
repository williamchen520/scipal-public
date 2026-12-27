"""N0.7 code index automation tests."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from code_rag import index as code_index
from services.imports import code_lane


class CodeIndexTests(unittest.TestCase):
    def test_index_success(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_CODE_DSN": "postgresql://x", "SCIPAL_CODE_INDEX_ASYNC": "0"}), mock.patch.object(
            code_index, "index_library",
            return_value={"units": 3, "dim": 384},
        ):
            result = code_lane._index_code(
                {"library_id": "lib_default"}, {"snapshot_id": "snap_1"}
            )
        self.assertEqual(result["status"], "indexed")
        self.assertEqual(result["units"], 3)

    def test_index_failure_does_not_raise(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_CODE_DSN": "postgresql://x", "SCIPAL_CODE_INDEX_ASYNC": "0"}), mock.patch.object(
            code_index, "index_library", side_effect=RuntimeError("cuda missing")
        ):
            result = code_lane._index_code(
                {"library_id": "lib_default"}, {"snapshot_id": "snap_1"}
            )
        self.assertEqual(result["status"], "error")
        self.assertIn("cuda", result["error"])

    def test_index_is_queued_by_default(self) -> None:
        seen = []
        with mock.patch.dict(os.environ, {"SCIPAL_CODE_DSN": "postgresql://x"}), mock.patch.object(
            code_index, "index_library", return_value={"units": 3, "dim": 384}
        ), mock.patch.object(code_lane, "submit_background", side_effect=lambda fn: (seen.append(1), fn())):
            result = code_lane._index_code({"library_id": "lib_default"}, {"snapshot_id": "snap_1"})
        self.assertEqual(result["status"], "queued")
        self.assertEqual(seen, [1])

    def test_index_skipped_without_dsn(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_CODE_DSN": ""}):
            result = code_lane._index_code({"library_id": "lib_default"}, {})
        self.assertEqual(result["status"], "skipped")

    def test_index_import_does_not_load_sentence_transformers(self) -> None:
        root = Path(__file__).resolve().parent.parent
        script = (
            "import sys; sys.modules['sentence_transformers'] = None; "
            "import code_rag.index; print('ok')"
        )
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "ok")


if __name__ == "__main__":
    unittest.main()
