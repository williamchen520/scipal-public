"""P1.3 PostgreSQL backup/restore checks (no SQLite)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import personal_backup
from scripts.personal_backup import backup, restore, sha256, verify_evidence_audit


class PersonalBackupTest(unittest.TestCase):
    def _fake_backup(self, root: Path):
        def fake_dump(dsn, plaintext):
            Path(plaintext).write_bytes(b"PGDMP-test")

        def fake_encrypt(plaintext, encrypted, passphrase):
            Path(encrypted).write_bytes(b"encrypted:" + Path(plaintext).read_bytes())

        with mock.patch.object(personal_backup, "_pg_dump", side_effect=fake_dump), \
             mock.patch.object(personal_backup, "_pg_restore_list"), \
             mock.patch.object(personal_backup, "_encrypt", side_effect=fake_encrypt), \
             mock.patch.object(
                 personal_backup, "_check_client_major", return_value=(16, 16),
             ), \
             mock.patch.object(
                 personal_backup, "_table_digests",
                 return_value={"public.audit_events": "a1", "public.rag_evidence": "e1"},
             ):
            return backup(
                "postgresql://source/scipal_core", root / "backups",
                passphrase="test-pass", config_files=[],
            )

    def test_backup_uses_pg_dump_and_does_not_store_dsn_or_passphrase(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = self._fake_backup(root)
            manifest_text = Path(result["manifest"]).read_text(encoding="utf-8")
            manifest = json.loads(manifest_text)
            self.assertEqual(manifest["database_label"], "core")
            self.assertEqual(manifest["dsn_env"], "SCIPAL_CORE_DSN")
            self.assertNotIn("postgresql://source", manifest_text)
            self.assertNotIn("test-pass", manifest_text)
            self.assertTrue(Path(result["backup"]).is_file())
            self.assertTrue(Path(result["config_archive"]).is_file())
            self.assertEqual(manifest["backup_sha256"], sha256(Path(result["backup"])))

    def test_restore_requires_force_and_verifies_evidence_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = self._fake_backup(root)
            with self.assertRaises(ValueError):
                restore(Path(result["manifest"]), "postgresql://target", root / "cfg")

            def fake_decrypt(encrypted, plaintext, passphrase):
                Path(plaintext).write_bytes(b"PGDMP-test")

            with mock.patch.object(personal_backup, "_decrypt", side_effect=fake_decrypt), \
                 mock.patch.object(personal_backup, "_pg_restore"), \
                 mock.patch.object(
                     personal_backup, "_check_client_major", return_value=(16, 16),
                 ), \
                 mock.patch.object(
                     personal_backup, "_table_digests",
                     return_value={"public.audit_events": "a1", "public.rag_evidence": "e1"},
                 ):
                report = restore(
                    Path(result["manifest"]), "postgresql://target", root / "cfg",
                    passphrase="test-pass", force=True,
                )
            self.assertTrue(report["verify"]["ok"], report)

    def test_restore_refuses_backup_sha256_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = self._fake_backup(root)
            Path(result["backup"]).write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                restore(
                    Path(result["manifest"]), "postgresql://target",
                    root / "cfg", passphrase="test-pass", force=True,
                )

    def test_verify_detects_audit_evidence_change(self):
        manifest = {
            "table_digests": {
                "public.audit_events": "a1",
                "public.rag_evidence": "e1",
            }
        }
        with mock.patch.object(
            personal_backup, "_table_digests",
            return_value={"public.audit_events": "a1", "public.rag_evidence": "changed"},
        ):
            report = verify_evidence_audit(manifest, "postgresql://target")
        self.assertFalse(report["ok"])
        self.assertFalse(report["tables"]["public.rag_evidence"]["equal"])

    def test_client_major_mismatch_is_refused(self):
        with mock.patch.object(personal_backup, "_tool_major", return_value=17), \
             mock.patch.object(personal_backup, "_server_major", return_value=16):
            with self.assertRaises(RuntimeError) as ctx:
                personal_backup._check_client_major("pg_restore", "postgresql://target")
        self.assertIn("does not match PostgreSQL server major", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
