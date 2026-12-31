"""M-1: API binds to loopback by default; LAN/container must opt in."""

from __future__ import annotations

import unittest
from pathlib import Path

from config.settings import HOST, server_host


class DefaultHostTests(unittest.TestCase):
    def test_default_is_loopback(self) -> None:
        self.assertEqual(HOST, "127.0.0.1")
        self.assertEqual(server_host({}), "127.0.0.1")
        self.assertEqual(server_host({"SCIPAL_HOST": ""}), "127.0.0.1")

    def test_explicit_all_interfaces_is_preserved(self) -> None:
        self.assertEqual(
            server_host({"SCIPAL_HOST": "0.0.0.0"}), "0.0.0.0"
        )

    def test_api_server_and_container_configs_are_explicit(self) -> None:
        api_source = Path("api_server.py").read_text(encoding="utf-8")
        self.assertIn("server_host()", api_source)
        self.assertNotIn('os.environ.get("SCIPAL_HOST", "0.0.0.0")', api_source)
        for name in (
            "deploy/docker-compose.yml",
            "deploy/docker-compose.staging.yml",
        ):
            self.assertIn('SCIPAL_HOST: "0.0.0.0"', Path(name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
