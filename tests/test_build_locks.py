"""P4: build dependencies are split and locked per target."""

import unittest
from pathlib import Path


class BuildLockTest(unittest.TestCase):
    def test_build_locks_exist_and_hashed(self) -> None:
        for name in ("mineru", "pdf", "grobid"):
            lock = Path(f"build_db/requirements-{name}.lock")
            self.assertTrue(lock.is_file(), name)
            self.assertIn("--hash=sha256:", lock.read_text(encoding="utf-8"), name)

    def test_build_manifest_is_not_a_shared_install(self) -> None:
        text = Path("build_db/requirements-build.txt").read_text(encoding="utf-8")
        self.assertIn("requirements-mineru.lock", text)
        self.assertNotIn("mineru[core]==", text)


if __name__ == "__main__":
    unittest.main()
