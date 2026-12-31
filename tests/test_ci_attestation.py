"""CI remote attestation summary tests."""

from __future__ import annotations

import unittest

from scripts.ci_attestation import build_attestation
from scripts.local_merge_gate import DEPENDENCY_FILES, GATE_FILES, build_report
from scripts.publish_gate_status import (
    build_comment_body,
    build_status_payload,
    publish_comment,
    validate_gate_report,
)


def _check(name: str, status: str, conclusion: str, ident: int = 1) -> dict:
    return {
        "id": ident,
        "name": name,
        "status": status,
        "conclusion": conclusion,
        "started_at": "2026-12-27T00:00:00Z",
        "completed_at": "2026-12-27T00:01:00Z",
        "html_url": f"https://github.com/example/check/{ident}",
        "details_url": f"https://github.com/example/details/{ident}",
        "check_suite": {"id": 99},
    }


def _local_report(status: str = "passed") -> dict:
    return build_report(
        commit="a" * 40,
        tree="b" * 40,
        base="dev",
        merge_base_sha="c" * 40,
        status=status,
        local_ci_exit_code=0,
        summary={
            "status": "pass",
            "exit_code": 0,
            "tests_run": 10,
            "tests_skipped": 0,
            "failures": 0,
            "errors": 0,
        },
        gate_files={path: "a" * 64 for path in GATE_FILES},
        dependency_files={path: "d" * 64 for path in DEPENDENCY_FILES},
        test_target_sha256="e" * 64,
        test_target_count=10,
        generated_at="2026-12-27T00:00:00+00:00",
    )


class CiAttestationTests(unittest.TestCase):
    def test_green_attestation_keeps_remote_urls_and_digest(self) -> None:
        attestation = build_attestation(
            "williamchen520/sci-pal",
            "a" * 40,
            tree="b" * 40,
            check_runs=[_check("tests", "completed", "success")],
            workflow_runs=[{
                "id": 7,
                "name": "PR",
                "event": "pull_request",
                "status": "completed",
                "conclusion": "success",
                "run_number": 12,
                "html_url": "https://github.com/example/actions/runs/7",
            }],
            check_suites=[{
                "id": 99,
                "status": "completed",
                "conclusion": "success",
                "head_sha": "a" * 40,
                "app": {"slug": "github-actions"},
            }],
            generated_at="2026-12-27T00:00:00+00:00",
        )
        self.assertTrue(attestation["checks"]["green"])
        self.assertEqual(attestation["check_runs"][0]["check_suite_id"], 99)
        self.assertEqual(
            attestation["workflow_runs"][0]["html_url"],
            "https://github.com/example/actions/runs/7",
        )
        self.assertEqual(attestation["check_suites"][0]["conclusion"], "success")
        self.assertEqual(len(attestation["attestation_sha256"]), 64)

    def test_red_checks_and_local_gate_are_distinct(self) -> None:
        attestation = build_attestation(
            "williamchen520/sci-pal",
            "a" * 40,
            tree="b" * 40,
            check_runs=[_check("tests", "completed", "failure")],
            workflow_runs=[],
            check_suites=[],
            local_gate={
                "schema": "scipal.local_merge_gate.v1",
                "commit": "a" * 40,
                "tree": "b" * 40,
                "status": "passed",
                "tests_run": 2924,
                "tests_skipped": 0,
            },
        )
        self.assertFalse(attestation["checks"]["green"])
        self.assertEqual(attestation["checks"]["red"], ["tests"])
        self.assertEqual(attestation["local_gate"]["tests_run"], 2924)
        self.assertEqual(attestation["local_gate"]["status"], "passed")

    def test_publish_validation_rejects_failed_or_mismatched_report(self) -> None:
        report = _local_report()
        self.assertEqual(validate_gate_report(report, "a" * 40), [])
        report["head_sha"] = "0" * 40
        self.assertTrue(any("target SHA" in item for item in validate_gate_report(report, "a" * 40)))
        report = _local_report(status="failed")
        self.assertTrue(any("did not pass" in item for item in validate_gate_report(report, "a" * 40)))

    def test_publish_payloads_include_sha_gate_hash_and_display_only_notice(self) -> None:
        report = _local_report()
        body = build_comment_body(report, "a" * 40)
        status = build_status_payload(report, "a" * 40)
        self.assertIn("a" * 40, body)
        self.assertIn(report["gate_script_sha256"], body)
        self.assertIn("display only", body.lower())
        self.assertEqual(status["state"], "success")
        self.assertIn("display only", status["description"].lower())
        self.assertIn("a" * 12, status["description"])

    def test_publish_comment_refuses_invalid_report_without_calling_api(self) -> None:
        calls: list[tuple] = []
        def fake_request(*args, **kwargs):
            calls.append((args, kwargs))
            return 201, {}
        report = _local_report(status="failed")
        with self.assertRaises(ValueError):
            publish_comment(
                repo="williamchen520/sci-pal",
                pr=1,
                sha="a" * 40,
                report=report,
                token="tok",
                request=fake_request,
            )
        self.assertEqual(calls, [])

    def test_publish_comment_posts_expected_payload(self) -> None:
        calls: list[tuple] = []
        def fake_request(*args, **kwargs):
            calls.append((args, kwargs))
            if kwargs.get("method", "GET") == "GET":
                return 200, []
            return 201, {"id": 1}
        result = publish_comment(
            repo="williamchen520/sci-pal",
            pr=1,
            sha="a" * 40,
            report=_local_report(),
            token="tok",
            request=fake_request,
        )
        self.assertEqual(result["status"], 201)
        posts = [call for call in calls if call[1].get("method") == "POST"]
        self.assertEqual(len(posts), 1)
        self.assertEqual(
            posts[0][0],
            ("tok", "/repos/williamchen520/sci-pal/issues/1/comments"),
        )
        self.assertIn("body", posts[0][1]["payload"])


if __name__ == "__main__":
    unittest.main()
