"""ETH-03: delete endpoint and retention window."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from flask import Blueprint, Flask

from routes.papers_actions_pdf import register
from services.papers.retention import cutoff_iso, retention_days


class DeletePaperTest(unittest.TestCase):
    def test_delete_removes_pdf_and_xml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = root / "documents"
            xml_dir = root / "documents_xml"
            docs.mkdir(); xml_dir.mkdir()
            (docs / "p.pdf").write_bytes(b"%PDF")
            (xml_dir / "p.xml").write_text("<article/>", encoding="utf-8")
            store = SimpleNamespace(delete=lambda paper_id: "p.pdf")
            ctx = SimpleNamespace(documents_dir=docs, project_root=root, store=store)
            app = Flask(__name__)
            bp = Blueprint("papers_del", __name__)
            register(bp, ctx)
            app.register_blueprint(bp)
            resp = app.test_client().delete("/api/papers/p1")
            self.assertEqual(resp.status_code, 200)
            self.assertFalse((docs / "p.pdf").exists())
            self.assertFalse((xml_dir / "p.xml").exists())

    def test_retention_default_90(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SCIPAL_PAPER_RETENTION_DAYS", None)
            self.assertEqual(retention_days(), 90)
        self.assertTrue(cutoff_iso(90))


if __name__ == "__main__":
    unittest.main()
