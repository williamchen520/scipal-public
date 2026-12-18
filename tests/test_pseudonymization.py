"""P0.18 per-study pseudonymization and mapping vault."""

from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

from services.security.pseudonymization import (
    MappingVault,
    PseudonymizationError,
    Pseudonymizer,
)


class PseudonymizationTest(unittest.TestCase):
    def test_keyless_pseudonymization_is_refused(self):
        with self.assertRaises(PseudonymizationError):
            Pseudonymizer(master_key="")

    def test_per_study_keyed_pseudonym(self):
        one = Pseudonymizer(master_key="test-key")
        two = Pseudonymizer(master_key="other-key")
        a = one.pseudonymize("study-a", "SAMPLE-001")
        self.assertTrue(a.startswith("psn_"))
        self.assertEqual(a, one.pseudonymize("study-a", "SAMPLE-001"))
        self.assertNotEqual(a, one.pseudonymize("study-b", "SAMPLE-001"))
        self.assertNotEqual(a, two.pseudonymize("study-a", "SAMPLE-001"))
        self.assertNotEqual(a, "sha256:" + hashlib.sha256(b"SAMPLE-001").hexdigest())
        self.assertNotIn("SAMPLE-001", a)

    def test_deidentify_record_drops_unlisted_fields(self):
        pseudonymizer = Pseudonymizer(master_key="test-key")
        output = pseudonymizer.deidentify_record(
            {
                "sample_id": "SAMPLE-001",
                "group_name": ["G1", "G2"],
                "real_name": "Alice",
                "count": 4,
            },
            study_id="study-a",
            allowed_fields={"sample_id", "group_name", "count"},
        )
        self.assertEqual(
            set(output),
            {"sample_id", "group_name", "count"},
        )
        self.assertNotIn("SAMPLE-001", " ".join(output["group_name"]) + output["sample_id"])
        self.assertNotIn("real_name", output)
        self.assertEqual(output["count"], 4)

    def test_pseudonymize_text_replaces_identifier_tokens(self):
        pseudonymizer = Pseudonymizer(master_key="test-key")
        text = pseudonymizer.pseudonymize_text(
            "SAMPLE-001 and subject_42; keep sample_id and sample_name as fields",
            study_id="study-a",
        )
        self.assertNotIn("SAMPLE-001", text)
        self.assertNotIn("subject_42", text)
        self.assertEqual(text.count("psn_"), 2)
        self.assertIn("sample_id", text)
        self.assertIn("sample_name", text)

    def test_pseudonymize_text_accepts_custom_pattern(self):
        pseudonymizer = Pseudonymizer(master_key="test-key")
        text = pseudonymizer.pseudonymize_text(
            "CASE-123 needs review", study_id="study-a",
            extra_pattern=r"CASE-\d+",
        )
        self.assertNotIn("CASE-123", text)
        self.assertIn("psn_", text)

    def test_pseudonymize_text_replaces_known_ids_exactly(self):
        pseudonymizer = Pseudonymizer(master_key="test-key")
        text = pseudonymizer.pseudonymize_text(
            "CHIP001 and CHIP001 matched; CHIP001X stays",
            study_id="study-a",
            known_identifiers=["CHIP001"],
        )
        self.assertNotIn("CHIP001 and", text)
        self.assertEqual(text.count("psn_"), 2)
        self.assertIn("CHIP001X", text)

    def test_mapping_vault_record_and_resolve(self):
        class Cursor:
            def __init__(self, row=None):
                self.row = row

            def fetchone(self):
                return self.row

        class Connection:
            def __init__(self):
                self.value = None

            def execute(self, sql, params=()):
                if "INSERT INTO security.sample_pseudonym_vault" in " ".join(sql.split()):
                    self.value = params
                    return Cursor()
                return Cursor({"sample_id": self.value[3]} if self.value else None)

            def commit(self):
                return None

            def close(self):
                return None

        connection = Connection()
        vault = MappingVault(connection_factory=lambda: connection)
        vault.record("ws_1", "study-a", "SAMPLE-001", "psn_abc")
        self.assertEqual(vault.resolve("ws_1", "study-a", "psn_abc"), "SAMPLE-001")

    def test_vault_migration(self):
        text = Path("deploy/sql/133_sample_pseudonym_vault.sql").read_text(encoding="utf-8")
        self.assertIn("sample_pseudonym_vault", text)
        self.assertIn("pseudonym_id", text)
        self.assertIn("sample_id", text)
        self.assertIn("REVOKE", text)

    def test_vault_not_exposed_in_routes_or_frontend(self):
        hits = []
        for root in (Path("routes"), Path("frontend")):
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if path.is_file() and path.suffix in {".py", ".js", ".ts", ".tsx", ".html"}:
                    try:
                        if "sample_pseudonym_vault" in path.read_text(encoding="utf-8", errors="ignore"):
                            hits.append(str(path))
                    except OSError:
                        continue
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
