"""B4 MCP batch: default port, env unification, path encoding, human-only dispatch."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from unittest import mock

from mcp_server import _env, artifact_server, code_server, hypothesis_server


class McpPortTests(unittest.TestCase):
    def test_default_api_is_5000_and_code_api_is_5010(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(_env.api_url(), "http://127.0.0.1:5000")
        with mock.patch.dict(os.environ, {"SCIPAL_API_URL": "http://main:6000"}, clear=False):
            self.assertEqual(_env.api_url(), "http://main:6000")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(_env.code_api_url(), "http://127.0.0.1:5010")
        with mock.patch.dict(os.environ, {"SCIPAL_CODE_API_URL": "http://code:7000"}, clear=False):
            self.assertEqual(_env.code_api_url(), "http://code:7000")

    def test_code_server_main_api_uses_main_url_not_code_port(self) -> None:
        captured = {}

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return b'{"ok": true}'

        def urlopen(req, timeout=0):
            captured["url"] = req.full_url
            captured["timeout"] = timeout
            return Response()

        with mock.patch.dict(os.environ, {"SCIPAL_INTERNAL_TOKEN": "t"}, clear=False), mock.patch.object(
            code_server, "api_url", return_value="http://main:5000"
        ), mock.patch.object(code_server.urllib.request, "urlopen", side_effect=urlopen):
            self.assertEqual(code_server._api("/api/rag/plans"), {"ok": True})
        self.assertEqual(captured["url"], "http://main:5000/api/rag/plans")


class McpPathEncodingTests(unittest.TestCase):
    def test_rag_ids_are_encoded_as_single_path_segments(self) -> None:
        with mock.patch.object(code_server, "_api", return_value={}) as api:
            code_server.rag_plan_status("p/../x?y=1#")
            code_server.rag_job_status("job a/b")
        self.assertEqual(api.call_args_list[0].args[0], "/api/rag/plans/p%2F..%2Fx%3Fy%3D1%23")
        self.assertEqual(api.call_args_list[1].args[0], "/api/rag/jobs/job%20a%2Fb")

    def test_library_id_slash_is_encoded(self) -> None:
        with mock.patch.object(code_server, "_code_api", return_value={"hits": []}) as api:
            code_server.code_search("q", "lib/with/slash")
        self.assertEqual(api.call_args.args[0], "/libraries/lib%2Fwith%2Fslash/search")

    def test_query_values_use_urlencode(self) -> None:
        with mock.patch.object(artifact_server, "_call", return_value="{}") as call:
            artifact_server.artifact_list(owner="a&b=c", state="s p")
        path = call.call_args.args[1]
        self.assertIn("owner=a%26b%3Dc", path)
        self.assertIn("state=s+p", path)
        with mock.patch.object(hypothesis_server, "_call", return_value="{}") as call:
            hypothesis_server.hypothesis_candidates("h/1", "a&b")
        self.assertIn("/api/hypotheses/h%2F1/candidates?", call.call_args.args[1])
        self.assertIn("status=a%26b", call.call_args.args[1])


class McpDispatchAndLegacyTests(unittest.TestCase):
    def test_rag_dispatch_is_human_only_and_does_not_forward(self) -> None:
        with mock.patch.object(code_server, "_api") as api:
            with self.assertRaises(code_server.ToolError) as ctx:
                code_server.rag_dispatch("p1")
        api.assert_not_called()
        self.assertIn("human", str(ctx.exception).lower())

    def test_deprecated_scipal_server_removed(self) -> None:
        self.assertFalse(Path("mcp_server/scipal_server.py").exists())
        self.assertNotIn(
            "scipal_server.py", Path("mcp_server/selftest.py").read_text(encoding="utf-8")
        )


if __name__ == "__main__":
    unittest.main()
