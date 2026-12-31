"""NS-08: gate/publish scripts retry, timeout, dedupe, and plain-text output."""

from __future__ import annotations

import json
import unittest
from io import BytesIO, StringIO
from urllib.error import HTTPError, URLError
from contextlib import redirect_stdout
from unittest import mock

import scripts.github_api as github_api
from tests.test_ci_attestation import _local_report
from scripts.merge_when_green import wait_and_merge
from scripts.publish_gate_status import (
    STATUS_CONTEXT,
    build_status_payload,
    comment_marker,
    publish_comment,
    publish_status,
)


class _Response:
    def __init__(self, payload):
        self.status = 200
        self._data = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class GithubApiResilienceTests(unittest.TestCase):
    def test_retries_transient_http_then_succeeds(self) -> None:
        timeouts = []

        def fake_urlopen(request, timeout=None):
            timeouts.append(timeout)
            if len(timeouts) == 1:
                raise HTTPError(
                    request.full_url, 503, "busy", {}, BytesIO(b'{"message":"busy"}')
                )
            return _Response({"ok": True})

        with mock.patch.object(github_api.urllib.request, "urlopen", side_effect=fake_urlopen):
            status, data = github_api.request_json(
                "t",
                "/x",
                timeout=7.5,
                retries=2,
                backoff=0.1,
                sleep=lambda _: None,
            )
        self.assertEqual(status, 200)
        self.assertEqual(data, {"ok": True})
        self.assertEqual(timeouts, [7.5, 7.5])

    def test_network_error_after_retries_returns_status_zero(self) -> None:
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append(timeout)
            raise URLError("down")

        with mock.patch.object(github_api.urllib.request, "urlopen", side_effect=fake_urlopen):
            status, data = github_api.request_json(
                "t", "/x", retries=2, timeout=3, backoff=0, sleep=lambda _: None
            )
        self.assertEqual(status, 0)
        self.assertIn("URLError", data["error"])
        self.assertEqual(len(calls), 3)

    def test_non_transient_http_is_not_retried(self) -> None:
        calls = []

        def fake_urlopen(request, timeout=None):
            calls.append(timeout)
            raise HTTPError(request.full_url, 404, "missing", {}, BytesIO(b"not-json"))

        with mock.patch.object(github_api.urllib.request, "urlopen", side_effect=fake_urlopen):
            status, data = github_api.request_json(
                "t", "/x", retries=3, backoff=0, sleep=lambda _: None
            )
        self.assertEqual(status, 404)
        self.assertEqual(data, "not-json")
        self.assertEqual(len(calls), 1)


class PublishDedupeTests(unittest.TestCase):
    def setUp(self):
        self.report = _local_report()
        self.sha = "a" * 40
        self.marker = comment_marker(self.sha, self.report["report_sha256"])

    def test_existing_comment_is_not_posted_again(self) -> None:
        calls = []

        def fake_request(token, path, **kwargs):
            calls.append((token, path, kwargs))
            if kwargs.get("method", "GET") == "GET":
                return 200, [{"id": 7, "body": self.marker + "\nold"}]
            return 201, {"id": 8}

        result = publish_comment(
            repo="williamchen520/sci-pal",
            pr=1,
            sha=self.sha,
            report=self.report,
            token="tok",
            request=fake_request,
            backoff=0,
        )
        self.assertTrue(result["skipped"])
        self.assertEqual(result["comment_id"], 7)
        self.assertEqual(len([c for c in calls if c[2].get("method") == "POST"]), 0)

    def test_timeout_after_post_rechecks_before_retrying(self) -> None:
        calls = []
        get_count = {"n": 0}

        def fake_request(token, path, **kwargs):
            calls.append((token, path, kwargs))
            if kwargs.get("method", "GET") == "GET":
                get_count["n"] += 1
                if get_count["n"] == 1:
                    return 200, []
                return 200, [{"id": 9, "body": self.marker}]
            return 0, {"error": "timeout"}

        result = publish_comment(
            repo="williamchen520/sci-pal",
            pr=1,
            sha=self.sha,
            report=self.report,
            token="tok",
            request=fake_request,
            retries=2,
            backoff=0,
        )
        self.assertTrue(result["skipped"])
        self.assertIn("recovered", result["reason"])
        self.assertEqual(len([c for c in calls if c[2].get("method") == "POST"]), 1)

    def test_existing_status_is_not_posted_again(self) -> None:
        payload = build_status_payload(self.report, self.sha)
        calls = []

        def fake_request(token, path, **kwargs):
            calls.append((token, path, kwargs))
            if kwargs.get("method", "GET") == "GET":
                return 200, [
                    {
                        "context": STATUS_CONTEXT,
                        "state": payload["state"],
                        "description": payload["description"],
                    }
                ]
            return 201, {"id": 1}

        result = publish_status(
            repo="williamchen520/sci-pal",
            sha=self.sha,
            report=self.report,
            token="tok",
            request=fake_request,
            backoff=0,
        )
        self.assertTrue(result["skipped"])
        self.assertEqual(len([c for c in calls if c[2].get("method") == "POST"]), 0)


class MergeRecoveryTests(unittest.TestCase):
    def test_merge_timeout_recovers_from_pr_readback(self) -> None:
        sha = "a" * 40
        merge_sha = "b" * 40
        state = {"merged": False, "puts": 0}

        def fake_request(token, method, path, payload=None, **kwargs):
            if method == "PUT" and path.endswith("/merge"):
                state["puts"] += 1
                # Simulate the server merging but the response timing out.
                state["merged"] = True
                return 0, {"error": "timeout"}
            if method == "GET" and "/pulls/" in path:
                return 200, {
                    "head": {"sha": sha},
                    "mergeable": True,
                    "mergeable_state": "clean",
                    "labels": [{"name": "merge-approved"}],
                    "merged": state["merged"],
                    "merge_commit_sha": merge_sha if state["merged"] else None,
                }
            if method == "GET" and "/check-runs" in path:
                return 200, {
                    "check_runs": [
                        {
                            "name": "ci",
                            "status": "completed",
                            "conclusion": "success",
                            "started_at": "2026-01-01T00:00:00Z",
                            "id": 1,
                        }
                    ]
                }
            return 404, {}

        out = StringIO()
        with mock.patch("scripts.merge_when_green._request", side_effect=fake_request):
            with redirect_stdout(out):
                code = wait_and_merge(
                    "williamchen520/sci-pal",
                    1,
                    token="tok",
                    merge=True,
                    timeout=10,
                    interval=5,
                    retries=1,
                    backoff=0,
                    text=True,
                )
        self.assertEqual(code, 0)
        self.assertIn("MERGE_DONE", out.getvalue())
        self.assertIn("recovered=True", out.getvalue())
        self.assertEqual(state["puts"], 1)


if __name__ == "__main__":
    unittest.main()
