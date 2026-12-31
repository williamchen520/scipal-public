"""H5.5: hardened sandbox validation of materialized script bundles."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from code_rag.materializer import compute_bundle_hash
from code_rag.sandbox_validation import (
    SandboxValidationError,
    build_container_command,
    validate_bundle_in_sandbox,
)


IMAGE_ID = "sha256:" + "b" * 64
DEFAULT_FILES = {
    "demo/__init__.py": "__all__ = ['cli']\n",
    "demo/cli.py": "def main():\n    return 0\n",
    "tests/test_demo.py": (
        "import unittest\n"
        "class DemoTest(unittest.TestCase):\n"
        "    def test_ok(self):\n"
        "        self.assertTrue(True)\n"
    ),
}


def _pass(stdout: str = "", stderr: str = "") -> dict:
    return {
        "status": "passed",
        "failure_code": "",
        "exit_code": 0,
        "duration_seconds": 0.01,
        "stdout": stdout,
        "stderr": stderr,
    }


def _test_pass() -> dict:
    return _pass(stderr="Ran 1 test in 0.001s\n\nOK\n")


class SandboxValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _make_bundle(
        self,
        *,
        files=None,
        language: str = "python",
        command=None,
        tests=None,
        dependencies=None,
        image: str = "scipal-app:latest",
        image_digest: str = "",
    ):
        files = DEFAULT_FILES if files is None else files
        workspace = self.base / f"workspace-{len(list(self.base.iterdir()))}"
        workspace.mkdir()
        rows = []
        for path, content in sorted(files.items()):
            data = content.encode("utf-8") if isinstance(content, str) else content
            target = workspace / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            rows.append({
                "path": path,
                "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data),
                "status": "unchanged",
            })
        payload = {
            "schema": "scipal.runnable_script_bundle.v1",
            "kind": "runnable_script_bundle",
            "package": {"name": "demo", "language": language},
            "image": image,
            "image_digest": image_digest,
            "environment": {"runtime_image": image},
            "run_command": ["python", "-m", "demo.cli"] if command is None else command,
            "runnable": bool(
                ["python", "-m", "demo.cli"] if command is None else command
            ),
            "tests": ["tests/test_demo.py"] if tests is None else tests,
            "dependencies": [] if dependencies is None else dependencies,
            "files": rows,
            "test_status": "not_run",
            "tests_executed": False,
            "execution_verified": False,
        }
        digest = compute_bundle_hash(payload)
        bundle = {
            **payload,
            "bundle_id": "bundle_" + digest[:16],
            "bundle_hash": "sha256:" + digest,
        }
        return workspace, bundle

    def _seal(self, bundle):
        digest = compute_bundle_hash(bundle)
        return {
            **bundle,
            "bundle_id": "bundle_" + digest[:16],
            "bundle_hash": "sha256:" + digest,
        }

    def _call(self, workspace, bundle, outcomes=None, **kwargs):
        outcomes = outcomes or {}
        calls = []

        def fake_run(docker_bin, command, *, timeout, name, phase):
            calls.append((phase, command))
            outcome = outcomes.get(phase, _pass())
            if phase == "tests" and "tests" not in outcomes:
                outcome = _test_pass()
            if callable(outcome):
                outcome = outcome(command)
            return dict(outcome)

        with mock.patch(
            "code_rag.sandbox_validation._inspect_image", return_value=IMAGE_ID
        ), mock.patch(
            "code_rag.sandbox_validation._run_container", side_effect=fake_run
        ):
            result = validate_bundle_in_sandbox(
                bundle, workspace, **kwargs
            )
        return result, calls

    def test_valid_bundle_passes_entrypoint_and_tests(self) -> None:
        workspace, bundle = self._make_bundle()
        result, calls = self._call(workspace, bundle)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["failure_code"], "")
        self.assertEqual(result["scope"], ["dependencies", "entrypoint", "tests"])
        self.assertEqual(result["dependencies"]["status"], "not_applicable")
        self.assertEqual(result["entrypoint"]["status"], "passed")
        self.assertEqual(result["tests"]["status"], "passed")
        self.assertEqual(result["image_id"], IMAGE_ID)
        self.assertTrue(result["provenance"]["entrypoint_executed"])
        self.assertTrue(result["provenance"]["tests_executed"])
        self.assertFalse(result["provenance"]["host_environment_passed"])
        self.assertEqual(result["provenance"]["network"], "none")
        self.assertEqual(
            calls[0][1][calls[0][1].index("scipal-app:latest"):],
            ["scipal-app:latest", "-m", "demo.cli"],
        )
        self.assertEqual(
            result["tests"]["command"],
            ["python", "-m", "unittest", "-v", "tests/test_demo.py"],
        )
        self.assertEqual([phase for phase, _ in calls], ["entrypoint", "tests"])

    def test_dependency_probe_checks_required_and_skips_optional(self) -> None:
        dependencies = [
            {
                "name": "typing-extensions; python_version",
                "version": "",
                "source": "pyproject.toml",
            },
            {
                "name": "bbknn",
                "version": "",
                "source": "pyproject-bbknn",
            },
        ]
        workspace, bundle = self._make_bundle(dependencies=dependencies)
        probe = _pass(
            'SCIPAL_DEPS:{"installed":{"typing-extensions":"4.12.2"},'
            '"missing":[]}\n'
        )
        result, calls = self._call(
            workspace, bundle, outcomes={"dependency_probe": probe}
        )
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["dependencies"]["status"], "passed")
        self.assertEqual(result["dependencies"]["checked"], ["typing-extensions"])
        self.assertEqual(result["dependencies"]["optional_skipped"], ["bbknn"])
        self.assertEqual(
            result["dependencies"]["installed"], {"typing-extensions": "4.12.2"}
        )
        probe_command = calls[0][1]
        self.assertTrue(
            any(
                item == 'SCIPAL_SANDBOX_DEPENDENCIES=["typing-extensions"]'
                for item in probe_command
            )
        )
        self.assertEqual(
            [phase for phase, _ in calls],
            ["dependency_probe", "entrypoint", "tests"],
        )

    def test_missing_dependency_skips_entrypoint_and_tests(self) -> None:
        dependencies = [{
            "name": "scanpy", "version": "1.9", "source": "pyproject.toml",
        }]
        workspace, bundle = self._make_bundle(dependencies=dependencies)
        probe = _pass(
            'SCIPAL_DEPS:{"installed":{},"missing":["scanpy"]}\n'
        )
        result, calls = self._call(
            workspace, bundle, outcomes={"dependency_probe": probe}
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "dependencies_missing")
        self.assertEqual(result["dependencies"]["missing"], ["scanpy"])
        self.assertEqual(result["entrypoint"]["status"], "skipped")
        self.assertEqual(result["tests"]["status"], "skipped")
        self.assertEqual([phase for phase, _ in calls], ["dependency_probe"])

    def test_r_suggested_dependencies_are_optional(self) -> None:
        r_files = {
            "DESCRIPTION": (
                "Package: demoR\nVersion: 0.1.0\n"
                "Imports: limma\nSuggests: testthat\n"
            ),
            "R/run.R": "run <- function(x) x\n",
            "tests/testthat/test-run.R": "test_that('ok', {})\n",
        }
        dependencies = [
            {"name": "limma", "version": "", "source": "DESCRIPTION"},
            {
                "name": "testthat",
                "version": "",
                "source": "DESCRIPTION-suggests",
            },
        ]
        workspace, bundle = self._make_bundle(
            files=r_files,
            language="r",
            command=["Rscript", "run.R"],
            tests=["tests/testthat"],
            dependencies=dependencies,
        )
        probe = _pass("SCIPAL_DEPS:limma\t3.60.0\n")
        result, calls = self._call(
            workspace, bundle, outcomes={"dependency_probe": probe}
        )
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["dependencies"]["checked"], ["limma"])
        self.assertEqual(
            result["dependencies"]["optional_skipped"], ["testthat"]
        )
        self.assertIn(
            "SCIPAL_SANDBOX_DEPENDENCIES=limma", calls[0][1]
        )

    def test_dependency_probe_error_is_explicit(self) -> None:
        dependencies = [{
            "name": "scanpy", "source": "pyproject.toml",
        }]
        workspace, bundle = self._make_bundle(dependencies=dependencies)
        failure = {
            "status": "failed",
            "failure_code": "dependency_probe_failed",
            "exit_code": 1,
            "duration_seconds": 0.01,
            "stdout": "",
            "stderr": "probe failed",
        }
        result, calls = self._call(
            workspace, bundle, outcomes={"dependency_probe": failure}
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "dependency_probe_failed")
        self.assertEqual(len(calls), 1)

    def test_entrypoint_failure_does_not_hide_test_result(self) -> None:
        workspace, bundle = self._make_bundle()
        failure = {
            "status": "failed",
            "failure_code": "entrypoint_failed",
            "exit_code": 7,
            "duration_seconds": 0.01,
            "stdout": "",
            "stderr": "script error",
        }
        result, calls = self._call(
            workspace, bundle, outcomes={"entrypoint": failure}
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "entrypoint_failed")
        self.assertEqual(result["entrypoint"]["exit_code"], 7)
        self.assertEqual(result["tests"]["status"], "passed")
        self.assertEqual([phase for phase, _ in calls], ["entrypoint", "tests"])

    def test_entrypoint_timeout_is_explicit(self) -> None:
        workspace, bundle = self._make_bundle()
        timeout = {
            "status": "timeout",
            "failure_code": "entrypoint_timeout",
            "exit_code": None,
            "duration_seconds": 1.0,
            "stdout": "",
            "stderr": "",
        }
        result, _ = self._call(
            workspace, bundle, outcomes={"entrypoint": timeout}, timeout=1
        )
        self.assertEqual(result["failure_code"], "entrypoint_timeout")
        self.assertEqual(result["tests"]["status"], "passed")

    def test_test_failure_is_explicit(self) -> None:
        workspace, bundle = self._make_bundle()
        failure = {
            "status": "failed",
            "failure_code": "tests_failed",
            "exit_code": 1,
            "duration_seconds": 0.01,
            "stdout": "FAILED",
            "stderr": "",
        }
        result, _ = self._call(workspace, bundle, outcomes={"tests": failure})
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "tests_failed")
        self.assertEqual(result["entrypoint"]["status"], "passed")
        self.assertEqual(result["tests"]["exit_code"], 1)

    def test_python_zero_tests_is_a_failure(self) -> None:
        workspace, bundle = self._make_bundle()
        zero = _pass("Ran 0 tests in 0.001s\n\nOK\n")
        result, _ = self._call(workspace, bundle, outcomes={"tests": zero})
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "tests_not_executed")
        self.assertEqual(result["tests"]["status"], "failed")
        self.assertTrue(result["provenance"]["tests_executed"])

    def test_missing_entrypoint_fails_before_docker(self) -> None:
        workspace, bundle = self._make_bundle(command=[])
        with mock.patch(
            "code_rag.sandbox_validation._inspect_image"
        ) as inspect, mock.patch(
            "code_rag.sandbox_validation._run_container"
        ) as run:
            result = validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "entrypoint_missing")
        inspect.assert_not_called()
        run.assert_not_called()

    def test_missing_tests_fails_before_docker(self) -> None:
        workspace, bundle = self._make_bundle(tests=[])
        with mock.patch(
            "code_rag.sandbox_validation._inspect_image"
        ) as inspect, mock.patch(
            "code_rag.sandbox_validation._run_container"
        ) as run:
            result = validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(result["failure_code"], "tests_missing")
        inspect.assert_not_called()
        run.assert_not_called()

    def test_missing_test_target_is_explicit(self) -> None:
        workspace, bundle = self._make_bundle(tests=["tests/test_missing.py"])
        with mock.patch(
            "code_rag.sandbox_validation._inspect_image"
        ) as inspect:
            result = validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(result["failure_code"], "tests_target_missing")
        self.assertIn("not found", result["tests"]["stderr"])
        inspect.assert_not_called()

    def test_image_not_found_and_digest_mismatch(self) -> None:
        workspace, bundle = self._make_bundle()
        with mock.patch(
            "code_rag.sandbox_validation._inspect_image", return_value=""
        ), mock.patch("code_rag.sandbox_validation._run_container") as run:
            missing = validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(missing["failure_code"], "image_not_found")
        run.assert_not_called()

        workspace, bundle = self._make_bundle(
            image_digest="sha256:" + "a" * 64
        )
        with mock.patch(
            "code_rag.sandbox_validation._inspect_image", return_value=IMAGE_ID
        ), mock.patch("code_rag.sandbox_validation._run_container") as run:
            mismatch = validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(mismatch["failure_code"], "image_digest_mismatch")
        run.assert_not_called()

    def test_docker_unavailable_is_explicit(self) -> None:
        workspace, bundle = self._make_bundle()
        with mock.patch(
            "code_rag.sandbox_validation._inspect_image",
            side_effect=SandboxValidationError(
                "docker_unavailable", "docker missing"
            ),
        ):
            result = validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_code"], "docker_unavailable")

    def test_tampered_bundle_hash_is_rejected(self) -> None:
        workspace, bundle = self._make_bundle()
        bundle["package"]["name"] = "tampered"
        with self.assertRaises(SandboxValidationError) as caught:
            validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(caught.exception.code, "bundle_hash_mismatch")

    def test_workspace_hash_extra_and_missing_files_are_rejected(self) -> None:
        workspace, bundle = self._make_bundle()
        (workspace / "demo/cli.py").write_text("tampered\n", encoding="utf-8")
        with self.assertRaises(SandboxValidationError) as caught:
            validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(caught.exception.code, "workspace_file_hash_mismatch")

        workspace, bundle = self._make_bundle()
        (workspace / "extra.txt").write_text("extra\n", encoding="utf-8")
        with self.assertRaises(SandboxValidationError) as caught:
            validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(caught.exception.code, "workspace_extra_file")

        workspace, bundle = self._make_bundle()
        (workspace / "demo/cli.py").unlink()
        with self.assertRaises(SandboxValidationError) as caught:
            validate_bundle_in_sandbox(bundle, workspace)
        self.assertEqual(caught.exception.code, "workspace_file_missing")

    def test_unsafe_bundle_path_is_rejected_even_when_resigned(self) -> None:
        workspace, bundle = self._make_bundle()
        bundle["files"][0]["path"] = "../escape.py"
        with self.assertRaises(SandboxValidationError) as caught:
            validate_bundle_in_sandbox(self._seal(bundle), workspace)
        self.assertEqual(caught.exception.code, "invalid_bundle_path")

    def test_container_command_is_hardened_without_host_secrets(self) -> None:
        artifacts = self.base / "artifacts"
        artifacts.mkdir()
        command, name = build_container_command(
            self.base, "scipal-app:latest",
            ["python", "-c", "print('ok')"], 30,
            artifact_dir=artifacts,
            environment={"SCIPAL_SANDBOX_DEPENDENCIES": "[]"},
            container_name="scipal-test-container",
        )
        text = " ".join(command)
        self.assertEqual(name, "scipal-test-container")
        for flag in (
            "--network none", "--read-only", "--cap-drop ALL",
            "--security-opt no-new-privileges", "--user 65534:65534",
            "--memory 512m", "--cpus 0.5", "--pids-limit 128",
            "--tmpfs /tmp:rw,size=64m", "--network none",
        ):
            self.assertIn(flag, text)
        self.assertIn(":/workspace:ro", text)
        self.assertIn(":/artifacts:rw", text)
        self.assertNotIn("--privileged", text)
        self.assertNotIn("docker.sock", text)
        self.assertNotIn("OPENAI_API_KEY", text)
        self.assertNotIn("--env-file", text)
        self.assertEqual(
            command[command.index("scipal-app:latest"):],
            ["scipal-app:latest", "-c", "print('ok')"],
        )

    def test_python_execution_gets_src_layout_and_cache_env(self) -> None:
        workspace, bundle = self._make_bundle()
        _result, calls = self._call(workspace, bundle)
        self.assertEqual([phase for phase, _ in calls], ["entrypoint", "tests"])
        for _phase, command in calls:
            text = " ".join(command)
            self.assertIn("PYTHONPATH=/workspace/src:/workspace", text)
            self.assertIn("NUMBA_CACHE_DIR=/tmp/numba-cache", text)
            self.assertIn("MPLCONFIGDIR=/tmp/matplotlib", text)

        r_files = {
            "DESCRIPTION": "Package: demoR\nVersion: 0.1.0\n",
            "run.R": "run <- function() 0\n",
            "tests/testthat/test-run.R": "test_that('ok', {})\n",
        }
        r_workspace, r_bundle = self._make_bundle(
            files=r_files,
            language="r",
            command=["Rscript", "run.R"],
            tests=["tests/testthat"],
        )
        _r_result, r_calls = self._call(r_workspace, r_bundle)
        for _phase, command in r_calls:
            self.assertNotIn("PYTHONPATH=/workspace/src:/workspace", " ".join(command))

    def test_r_and_nextflow_test_commands(self) -> None:
        r_files = {
            "DESCRIPTION": "Package: demoR\nVersion: 0.1.0\n",
            "run.R": "run <- function() 0\n",
            "tests/testthat/test-run.R": "test_that('ok', {})\n",
        }
        r_workspace, r_bundle = self._make_bundle(
            files=r_files, language="r", command=["Rscript", "run.R"],
            tests=["tests/testthat"],
        )
        r_result, r_calls = self._call(r_workspace, r_bundle)
        self.assertEqual(r_result["status"], "passed")
        self.assertEqual(
            r_result["tests"]["command"],
            ["Rscript", "-e", "testthat::test_dir('tests/testthat')"],
        )
        self.assertEqual(r_calls[-1][0], "tests")

        nf_files = {
            "nextflow.config": "manifest { name = 'demo' }\n",
            "main.nf": "workflow MAIN {}\n",
            "tests/test_main.nf": "workflow TEST {}\n",
        }
        nf_workspace, nf_bundle = self._make_bundle(
            files=nf_files, language="nextflow",
            command=["nextflow", "run", "main.nf"], tests=["tests"],
        )
        nf_result, nf_calls = self._call(nf_workspace, nf_bundle)
        self.assertEqual(nf_result["status"], "passed")
        self.assertEqual(
            nf_result["tests"]["command"], ["nf-test", "test", "tests"]
        )
        nf_text = " ".join(nf_calls[-1][1])
        self.assertIn("NXF_HOME=/tmp/nxf-home", nf_text)
        self.assertIn("NXF_WORK=/tmp/nxf-work", nf_text)
        self.assertIn("NXF_OFFLINE=true", nf_text)
        self.assertIn("cp -a /workspace/. /tmp/ws/", nf_text)
        self.assertIn("nextflow-25.10.4-one.jar", nf_text)
        self.assertIn("nf-schema-2.5.1", nf_text)

    def test_artifacts_are_collected_from_outside_workspace(self) -> None:
        workspace, bundle = self._make_bundle()
        artifacts = self.base / "collected"

        def tests_outcome(_command):
            (artifacts / "result.txt").write_bytes(b"artifact\n")
            return _test_pass()

        result, _ = self._call(
            workspace, bundle,
            outcomes={"tests": tests_outcome},
            artifact_dir=artifacts,
        )
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["artifact_dir"], str(artifacts.resolve()))
        self.assertEqual(
            [item["path"] for item in result["artifacts"]], ["result.txt"]
        )
        self.assertEqual(
            result["artifacts"][0]["sha256"],
            hashlib.sha256(b"artifact\n").hexdigest(),
        )
        self.assertTrue(result["provenance"]["artifact_sha256"])

    def test_artifact_dir_inside_workspace_is_rejected(self) -> None:
        workspace, bundle = self._make_bundle()
        with mock.patch("code_rag.sandbox_validation._run_container") as run:
            with self.assertRaises(SandboxValidationError) as caught:
                validate_bundle_in_sandbox(
                    bundle, workspace, artifact_dir=workspace / "artifacts"
                )
        self.assertEqual(
            caught.exception.code, "artifact_dir_inside_workspace"
        )
        run.assert_not_called()

    def test_nothing_requested_is_rejected(self) -> None:
        workspace, bundle = self._make_bundle()
        with self.assertRaises(SandboxValidationError) as caught:
            validate_bundle_in_sandbox(
                bundle, workspace,
                run_entrypoint=False, run_tests=False,
            )
        self.assertEqual(caught.exception.code, "nothing_requested")


if __name__ == "__main__":
    unittest.main()
