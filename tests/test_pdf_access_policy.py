"""ETH-01: restricted PDFs need explicit opt-in; CC BY stays served."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from flask import Flask

from routes.papers_actions_pdf import register
from services.papers.access_policy import allow_restricted_pdf, can_delete_paper, can_read_pdf, is_restricted


class PdfAccessPolicyTest(unittest.TestCase):
    def test_nc_nd_restricted(self) -> None:
        self.assertTrue(is_restricted("CC BY-NC 4.0"))
        self.assertTrue(is_restricted("CC BY-ND"))
        self.assertFalse(is_restricted("CC BY 4.0"))

    def test_opt_in(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SCIPAL_PDF_ALLOW_RESTRICTED", None)
            self.assertFalse(allow_restricted_pdf("CC BY-NC"))
        with mock.patch.dict(os.environ, {"SCIPAL_PDF_ALLOW_RESTRICTED": "1"}):
            self.assertTrue(allow_restricted_pdf("CC BY-NC"))

    def test_uploader_only(self) -> None:
        self.assertTrue(can_read_pdf("CC BY-NC", "alice", "alice"))
        self.assertFalse(can_read_pdf("CC BY-NC", "alice", "bob"))
        self.assertTrue(can_read_pdf("CC BY-NC", "", "bob"))
        self.assertTrue(can_read_pdf("CC BY", "alice", "bob"))

    def test_delete_owner(self) -> None:
        self.assertTrue(can_delete_paper("alice", "alice"))
        self.assertFalse(can_delete_paper("alice", "bob"))
        self.assertTrue(can_delete_paper("", "bob"))

    def test_route_blocks_nc(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "p.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            ctx = SimpleNamespace(
                documents_dir=Path(tmp),
                paper_filename=lambda paper_id: {"filename": "p.pdf", "license": "CC BY-NC"},
            )
            app = Flask(__name__)
            bp = __import__("flask").Blueprint("papers", __name__)
            register(bp, ctx)
            app.register_blueprint(bp)
            with mock.patch.dict(os.environ, {"SCIPAL_REQUIRE_SIGNED_PDF": "0"}):
                resp = app.test_client().get("/api/papers/p1/pdf")
            self.assertEqual(resp.status_code, 403)


if __name__ == "__main__":
    unittest.main()
