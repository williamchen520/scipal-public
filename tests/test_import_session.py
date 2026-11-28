"""N0 import session validation tests."""

from __future__ import annotations

import unittest

from services.imports import session


class ImportSessionTests(unittest.TestCase):
    def test_empty_items_rejected(self) -> None:
        with self.assertRaises(session.ImportSessionError):
            session.create_import(tenant_id="default", library_id="lib", origin="manual", items=[])

    def test_invalid_origin_rejected(self) -> None:
        with self.assertRaises(session.ImportSessionError):
            session.create_import(
                tenant_id="default",
                library_id="lib",
                origin="cron",
                items=[{"uri": "a.pdf"}],
            )

    def test_missing_library_rejected(self) -> None:
        with self.assertRaises(session.ImportSessionError):
            session.create_import(
                tenant_id="default", library_id="", origin="manual", items=[{"uri": "a.pdf"}]
            )

    def test_stage_mapping(self) -> None:
        self.assertEqual(session.stage_for("needs_review"), "needs_review")
        self.assertEqual(session.stage_for("routed"), "routing")
        self.assertEqual(session.stage_for("unknown"), "unknown")

    def test_error_code_mapping(self) -> None:
        self.assertEqual(session.error_code_for("abstract too short (86 chars)"), "abstract_too_short")
        self.assertEqual(session.error_code_for("file not found: x"), "file_not_found")
        self.assertEqual(session.error_code_for(""), "")

    def test_metadata_fields_merge_and_audit(self) -> None:
        payload = session.apply_metadata_fields(
            {"abstract": "old", "doi": "10.1/old"},
            {"doi": "10.1/new", "year": 2025, "abstract": "new abstract"},
            actor="user_1",
        )
        self.assertEqual(payload["doi"], "10.1/new")
        self.assertEqual(payload["year"], 2025)
        self.assertEqual(payload["metadata_audit"][-1]["by"], "user_1")
        self.assertIn("abstract", payload["metadata_audit"][-1]["fields"])

    def test_metadata_rejects_unknown_field(self) -> None:
        with self.assertRaises(session.ImportSessionError):
            session.apply_metadata_fields({}, {"password": "x"}, actor="u")

    def test_metadata_rejects_bad_year(self) -> None:
        with self.assertRaises(session.ImportSessionError):
            session.apply_metadata_fields({}, {"year": 1800}, actor="u")

    def test_too_many_items_rejected(self) -> None:
        with self.assertRaises(session.ImportSessionError):
            session.create_import(
                tenant_id="default",
                library_id="lib",
                origin="manual",
                items=[{"uri": "a.pdf"}] * 1001,
            )


if __name__ == "__main__":
    unittest.main()
