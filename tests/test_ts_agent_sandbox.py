"""TS Agent sandbox spec tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.agents.ts_agent_sandbox import (
    SandboxSpecError,
    build_sandbox_spec,
    docker_run_args,
)


class TsAgentSandboxTests(unittest.TestCase):
    def test_default_spec_is_hardened(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec = build_sandbox_spec(workspace_path=tmp)
        self.assertEqual(spec["network"], "none")
        self.assertTrue(spec["read_only_root"])
        self.assertTrue(spec["no_new_privileges"])
        self.assertEqual(spec["cap_drop"], ["ALL"])
        self.assertEqual(spec["user"], "65534:65534")
        self.assertEqual(spec["pids_limit"], 128)
        self.assertEqual(spec["workspace_mount"]["mode"], "ro")

    def test_docker_args_include_limits_and_no_host_mount(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = build_sandbox_spec(
                workspace_path=root / "workspace",
                artifact_path=root / "artifacts",
                timeout_seconds=30,
            )
            args = docker_run_args(spec, container_name="ts-agent-test")
        joined = " ".join(args)
        self.assertIn("--network none", joined)
        self.assertIn("--read-only", joined)
        self.assertIn("--cap-drop ALL", joined)
        self.assertIn("--security-opt no-new-privileges", joined)
        self.assertIn("--user 65534:65534", joined)
        self.assertIn("--pids-limit 128", joined)
        self.assertIn(":ro", joined)
        self.assertIn(":rw", joined)
        self.assertNotIn("--privileged", joined)

    def test_invalid_image_and_timeout_are_rejected(self):
        with self.assertRaises(SandboxSpecError):
            build_sandbox_spec(workspace_path=".", image="untrusted:latest")
        with self.assertRaises(SandboxSpecError):
            build_sandbox_spec(workspace_path=".", timeout_seconds=121)


if __name__ == "__main__":
    unittest.main()
