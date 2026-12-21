"""Desktop packaging command tests."""
from __future__ import annotations

import unittest
from pathlib import Path
from scripts.build_desktop import build_command

ROOT = Path(__file__).resolve().parents[1]


class DesktopPackagingTest(unittest.TestCase):
    def test_command_bundles_frontend_vue_and_backend(self):
        command = build_command(name="SciPalTest", windowed=True)
        joined = " ".join(command)
        self.assertIn("PyInstaller", joined)
        self.assertIn("--windowed", command)
        self.assertIn("SciPalTest", command)
        self.assertTrue(any(
            str(ROOT / "frontend") in part for part in command
        ))
        self.assertTrue(any(
            "web/dist" in part for part in command
        ))
        self.assertEqual(command[-1], str(ROOT / "scripts" / "scipal_desktop.py"))

    def test_remote_command_omits_frontend_and_backend_collection(self):
        command = build_command(name="SciPalRemote", remote=True)
        joined = " ".join(command)
        self.assertIn("--windowed", command)
        self.assertNotIn("--add-data", command)
        self.assertNotIn("--collect-submodules", command)
        self.assertNotIn("frontend", joined)
        self.assertEqual(
            command[-1], str(ROOT / "scripts" / "scipal_desktop_remote.py"),
        )


if __name__ == "__main__":
    unittest.main()
