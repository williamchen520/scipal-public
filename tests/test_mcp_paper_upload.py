from __future__ import annotations

import json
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
            with mock.patch.object(paper_server, "_upload", return_value='{"ok":true}') as upload:
                result = paper_server.paper_import_local([str(path)])
        self.assertEqual(result, '{"ok":true}')
        upload.assert_called_once()
        args = upload.call_args.args
        self.assertEqual(args[0], "/api/imports/upload")
        self.assertEqual([p.name for p in args[1]], ["paper.html"])
        self.assertEqual(args[2]["origin"], "dsh")

    def test_missing_file_is_rejected_before_network(self) -> None:
        result = json.loads(paper_server.paper_import_local(["missing-file.html"]))
        self.assertFalse(result["ok"])
        self.assertIn("file not found", result["error"])


if __name__ == "__main__":
    unittest.main()
