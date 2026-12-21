"""Desktop connection config tests."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.desktop_config import config_path, load_config, save_url
from scripts.scipal_desktop_remote import SetupBridge


class DesktopConfigTest(unittest.TestCase):
    def test_url_round_trip_in_configured_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"SCIPAL_DESKTOP_CONFIG_DIR": tmp}):
                self.assertEqual(config_path(), Path(tmp) / "desktop.json")
                save_url("https://scipal.example")
                self.assertEqual(
                    load_config().get("url"), "https://scipal.example",
                )

    def test_rejects_invalid_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                save_url("file:///tmp/remote.html", Path(tmp) / "desktop.json")

    def test_setup_bridge_saves_valid_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_file = Path(tmp) / "desktop.json"
            bridge = SetupBridge(config_file)
            self.assertFalse(bridge.save("not-a-url")["ok"])
            result = bridge.save("https://scipal.example")
            self.assertTrue(result["ok"])
            self.assertEqual(load_config(config_file).get("url"), "https://scipal.example")


if __name__ == "__main__":
    unittest.main()
