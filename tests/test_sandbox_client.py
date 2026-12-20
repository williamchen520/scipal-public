"""Sandbox worker HTTP client tests."""
from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from services.runtime.sandbox_client import SandboxClientError, execute_proposal


class _Response:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return json.dumps({"status": "passed", "exit_code": 0}).encode("utf-8")


class SandboxClientTest(unittest.TestCase):
    def test_execute_posts_proposal_and_token(self):
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["token"] = request.headers.get("X-scipal-sandbox-token")
            captured["timeout"] = timeout
            return _Response()

        with mock.patch(
            "services.runtime.sandbox_client.urllib.request.urlopen",
            side_effect=fake_urlopen,
        ):
            result = execute_proposal(
                {"files": [{"path": "src/a.py", "content": "x"}]},
                test_module="tests.test_a", language="python",
                url="http://sandbox:5020", token="token", timeout=30,
            )
        self.assertEqual(result["status"], "passed")
        self.assertEqual(captured["url"], "http://sandbox:5020/execute")
        self.assertEqual(captured["payload"]["test_module"], "tests.test_a")
        self.assertEqual(captured["payload"]["proposal"]["files"][0]["path"], "src/a.py")
        self.assertEqual(captured["token"], "token")
        self.assertEqual(captured["timeout"], 45)

    def test_missing_sandbox_config_raises(self):
        with mock.patch.dict(os.environ, {
            "SCIPAL_SANDBOX_URL": "", "SCIPAL_SANDBOX_TOKEN": "",
        }):
            with self.assertRaises(SandboxClientError):
                execute_proposal(
                    {"files": [{"path": "src/a.py", "content": "x"}]},
                    test_module="tests.test_a",
                )


if __name__ == "__main__":
    unittest.main()
