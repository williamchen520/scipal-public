"""E7 tenant-scoped import routing tests."""

from __future__ import annotations

import unittest
from pathlib import Path

from services.imports import session, upload
from services.imports.router import route


class ImportTenantRoutingTest(unittest.TestCase):
    def test_staging_and_source_roots_are_tenant_scoped(self):
        a = upload.staging_root("acme")
        b = upload.staging_root("beta")
        self.assertNotEqual(a, b)
        self.assertEqual(a.parts[-4:], ("tenants", "acme", "imports", "staging"))
        self.assertEqual(upload.source_root("acme").parts[-4:], ("tenants", "acme", "imports", "source"))

    def test_invalid_tenant_rejected(self):
        with self.assertRaises(upload.UploadError):
            upload.staging_root("../other")
        with self.assertRaises(session.ImportSessionError):
            session.create_import(tenant_id="bad tenant", library_id="", origin="manual", items=[{"uri": "a.pdf"}])

    def test_format_lanes_remain_split(self):
        self.assertEqual(route("jats").lane, "paper")
        self.assertEqual(route("pdf").lane, "paper")
        self.assertEqual(route("html").lane, "paper")
        self.assertEqual(route("python").lane, "code")
        self.assertEqual(route("repo").lane, "code")
        self.assertEqual(route("unknown").lane, "quarantine")


if __name__ == "__main__":
    unittest.main()
