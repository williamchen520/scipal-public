"""Path guard: no absolute/outside paths, safe filenames."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.security.path_guard import PathGuardError, resolve_within, safe_filename, validate_id, validate_pmcid
from tests.support.env_gate import env_gated


def _symlink_available() -> bool:
    try:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.txt"
            source.write_text("x", encoding="utf-8")
            (Path(tmp) / "link.txt").symlink_to(source)
        return True
    except OSError:
        return False


class PathGuardTest(unittest.TestCase):
    def test_relative_inside_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.pdf").write_bytes(b"x")
            self.assertEqual(resolve_within(root, "a.pdf"), (root / "a.pdf").resolve())

    def test_absolute_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(PathGuardError):
                resolve_within(tmp, str(Path(tmp) / "a.pdf"))

    def test_parent_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(PathGuardError):
                resolve_within(tmp, "../outside.pdf")

    @env_gated(_symlink_available())
    def test_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            root.mkdir()
            outside = Path(tmp) / "outside.pdf"
            outside.write_bytes(b"x")
            try:
                (root / "link.pdf").symlink_to(outside)
            except OSError:
                self.skipTest("symlink privilege unavailable")
            with self.assertRaises(PathGuardError):
                resolve_within(root, "link.pdf")

    def test_safe_filename_strips_path(self):
        self.assertEqual(safe_filename("../a b.pdf"), "a_b.pdf")

    def test_empty_filename_rejected(self):
        with self.assertRaises(PathGuardError):
            safe_filename("..")

    def test_pmcid_validation(self):
        self.assertEqual(validate_pmcid("pmc123"), "PMC123")
        with self.assertRaises(PathGuardError):
            validate_pmcid("../PMC1")
        with self.assertRaises(PathGuardError):
            validate_pmcid("PMC")

    def test_id_validation(self):
        self.assertEqual(validate_id("abc_123456"), "abc_123456")
        with self.assertRaises(PathGuardError):
            validate_id("../x")


if __name__ == "__main__":
    unittest.main()
