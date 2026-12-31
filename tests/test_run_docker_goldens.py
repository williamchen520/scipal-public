"""Scheduling runner tests for real Docker materialization goldens."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.run_docker_goldens import (
    SUITES,
    DockerGoldensError,
    run_docker_goldens,
    select_suites,
)


class _Result:
    def __init__(self, returncode: int = 0, stdout: str = "", stderr: str = ""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class DockerGoldensRunnerTests(unittest.TestCase):
    def test_select_suites_all_and_subset(self) -> None:
        self.assertEqual(select_suites("all"), list(SUITES))
        self.assertEqual(select_suites("scanpy, r,scanpy"), ["scanpy", "r"])
        with self.assertRaises(DockerGoldensError) as caught:
            select_suites("unknown")
        self.assertEqual(caught.exception.code, "unknown_suite")

    def test_all_suites_pass_and_write_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.json"
            report = run_docker_goldens(
                list(SUITES),
                output=output,
                image_lookup=lambda _image: "sha256:" + "a" * 64,
                run=lambda *args, **kwargs: _Result(stdout="OK\n"),
            )
            self.assertEqual(report["status"], "passed")
            self.assertEqual(len(report["suites"]), len(SUITES))
            self.assertTrue(all(row["status"] == "passed" for row in report["suites"]))
            self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["status"], "passed")

    def test_missing_image_is_blocked_with_failure_code(self) -> None:
        report = run_docker_goldens(
            ["scanpy"],
            image_lookup=lambda _image: "",
            run=lambda *args, **kwargs: self.fail("test must not run without image"),
        )
        self.assertEqual(report["status"], "failed")
        row = report["suites"][0]
        self.assertEqual(row["status"], "blocked")
        self.assertEqual(row["failure_code"], "image_missing")

    def test_test_failure_keeps_stdout_stderr_tail(self) -> None:
        report = run_docker_goldens(
            ["r"],
            image_lookup=lambda _image: "sha256:" + "b" * 64,
            run=lambda *args, **kwargs: _Result(
                returncode=1, stdout="stdout-tail", stderr="stderr-tail"
            ),
        )
        self.assertEqual(report["status"], "failed")
        row = report["suites"][0]
        self.assertEqual(row["status"], "failed")
        self.assertEqual(row["failure_code"], "unittest_failed")
        self.assertIn("stdout-tail", row["stdout_tail"])
        self.assertIn("stderr-tail", row["stderr_tail"])


if __name__ == "__main__":
    unittest.main()
