from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mcp_server import _forward, paper_server


class ForwardUploadTests(unittest.TestCase):
    def test_multipart_contains_file_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.html"
            path.write_bytes(b"<html>paper</html>")
            body, content_type = _forward._encode_multipart(
                [path], {"library_id": "lib_scipal_self", "origin": "dsh"}
            )
        self.assertIn("multipart/form-data; boundary=", content_type)
        self.assertIn(b"<html>paper</html>", body)
        self.assertIn(b'name="files"', body)
        self.assertIn(b'filename="paper.html"', body)

    def test_401_has_actionable_hint(self) -> None:
        with mock.patch.object(_forward, "_http_raw", return_value=(401, '{"error":"unauthorized"}')):
            result = json.loads(_forward._call("GET", "/api/imports"))
        self.assertFalse(result["ok"])
        self.assertIn("SCIPAL_INTERNAL_TOKEN", result["hint"])


class PaperImportUploadTests(unittest.TestCase):
    def test_import_uploads_bytes_not_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.html"
            path.write_bytes(b"<html>paper</html>")
            with mock.patch.dict(os.environ, {"SCIPAL_MCP_IMPORT_ROOT": tmp}, clear=False), \
                 mock.patch.object(paper_server, "_upload", return_value='{"ok":true}') as upload:
                result = paper_server.paper_import_local([str(path)])
        self.assertEqual(result, '{"ok":true}')
        upload.assert_called_once()
        args = upload.call_args.args
        self.assertEqual(args[0], "/api/imports/upload")
        self.assertEqual([p.name for p in args[1]], ["paper.html"])
        self.assertEqual(args[2]["origin"], "dsh")

    def test_missing_file_is_rejected_before_network(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"SCIPAL_MCP_IMPORT_ROOT": tmp}, clear=False
        ):
            result = json.loads(
                paper_server.paper_import_local([str(Path(tmp) / "missing-file.html")])
            )
        self.assertFalse(result["ok"])
        self.assertIn("file not found", result["error"])

    def test_import_rejects_path_outside_configured_root(self) -> None:
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
            path = Path(outside) / "outside.html"
            path.write_text("<html>outside</html>", encoding="utf-8")
            with mock.patch.dict(os.environ, {"SCIPAL_MCP_IMPORT_ROOT": root}, clear=False), \
                 mock.patch.object(paper_server, "_upload") as upload:
                result = json.loads(paper_server.paper_import_local([str(path)]))
        self.assertFalse(result["ok"])
        self.assertIn("configured import root", result["error"])
        upload.assert_not_called()


if __name__ == "__main__":
    unittest.main()
