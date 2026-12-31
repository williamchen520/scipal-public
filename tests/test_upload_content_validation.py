"""L-9: uploaded files must match their extension's content shape."""

from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from werkzeug.datastructures import FileStorage

from services.imports import upload


def _file(name: str, data: bytes) -> FileStorage:
    return FileStorage(stream=io.BytesIO(data), filename=name)


class UploadContentValidationTests(unittest.TestCase):
    def _save(self, files):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            upload, "staging_root", return_value=Path(tmp)
        ), mock.patch.object(
            upload.session,
            "create_import",
            return_value={"import_id": "imp_1"},
        ):
            return upload.save_uploaded_files(
                files, tenant_id="default", library_id="lib_default"
            )

    def test_valid_pdf_xml_htm_accepted(self) -> None:
        result = self._save(
            [
                _file("a.pdf", b"%PDF-1.7\nbody"),
                _file("b.xml", b"<?xml version='1.0'?><article/>"),
                _file("c.html", b"<!DOCTYPE html><html><body>ok</body></html>"),
            ]
        )
        self.assertEqual(result["import_id"], "imp_1")

    def test_fake_pdf_rejected(self) -> None:
        with self.assertRaises(upload.UploadError):
            self._save([_file("a.pdf", b"#!/bin/sh\nrm -rf /")])

    def test_xml_doctype_and_entity_rejected(self) -> None:
        for payload in (
            b"<!DOCTYPE article><article/>",
            b"<!ENTITY x SYSTEM 'file:///etc/passwd'><article>&x;</article>",
        ):
            with self.subTest(payload=payload), self.assertRaises(upload.UploadError):
                self._save([_file("a.xml", payload)])

    def test_html_entity_and_dtd_subset_rejected(self) -> None:
        for payload in (
            b"<html><!ENTITY x SYSTEM 'file:///etc/passwd'></html>",
            b"<!DOCTYPE html [<!ELEMENT html ANY>]><html></html>",
        ):
            with self.subTest(payload=payload), self.assertRaises(upload.UploadError):
                self._save([_file("a.html", payload)])

    def test_local_fake_pdf_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            upload, "staging_root", return_value=Path(tmp)
        ), mock.patch.object(upload, "source_root", return_value=Path(tmp)):
            path = Path(tmp) / "fake.pdf"
            path.write_bytes(b"not a pdf")
            with self.assertRaises(upload.UploadError):
                upload.save_local_paths(
                    ["fake.pdf"], tenant_id="default", library_id="lib_default"
                )


if __name__ == "__main__":
    unittest.main()
