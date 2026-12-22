"""Desktop release verification tests."""
from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.check_desktop_release import ReleaseCheckError, verify_release


class DesktopReleaseCheckTests(unittest.TestCase):
    def _artifact(self, root: Path) -> Path:
        name = "SciPalRemote"
        zip_path = root / f"{name}.zip"
        zip_path.write_bytes(b"fake-zip")
        digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
        (root / f"{name}.zip.sha256").write_text(
            f"{digest}  {zip_path.name}\n", encoding="utf-8",
        )
        exe = root / name / f"{name}.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"fake-exe")
        return root

    def test_valid_release_reports_checksums_and_signature(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._artifact(Path(tmp))
            report = verify_release(
                root,
                signature_checker=lambda path: {"status": "Valid", "valid": True},
            )
        self.assertEqual(report["name"], "SciPalRemote")
        self.assertTrue(report["signed"])
        self.assertEqual(report["signature_status"], "Valid")
        self.assertEqual(len(report["zip_sha256"]), 64)
        self.assertEqual(report["channel"], "stable")
        self.assertEqual(report["update_policy"], "manual-verified-portable")

    def test_checksum_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._artifact(Path(tmp))
            (root / "SciPalRemote.zip.sha256").write_text(
                "0" * 64 + "  SciPalRemote.zip\n", encoding="utf-8",
            )
            with self.assertRaises(ReleaseCheckError) as ctx:
                verify_release(root)
        self.assertEqual(ctx.exception.code, "checksum_mismatch")

    def test_signature_can_be_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._artifact(Path(tmp))
            with self.assertRaises(ReleaseCheckError) as ctx:
                verify_release(
                    root, require_signature=True,
                    signature_checker=lambda path: {"status": "NotSigned", "valid": False},
                )
        self.assertEqual(ctx.exception.code, "signature_required")


if __name__ == "__main__":
    unittest.main()
