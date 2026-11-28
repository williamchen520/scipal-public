"""S9 Phase 5 client tests."""

from __future__ import annotations

import unittest

from services.scheduler.client import AgentTaskClient


class ClientTests(unittest.TestCase):
    def test_defaults(self) -> None:
        client = AgentTaskClient(base_url="http://example.test", token="t")
        self.assertEqual(client.base_url, "http://example.test")
        self.assertEqual(client.token, "t")


if __name__ == "__main__":
    unittest.main()
