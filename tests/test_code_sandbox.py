from __future__ import annotations

import unittest
from pathlib import Path

from scripts.code_sandbox import artifacts_sha256, docker_command, proposal_sha256


class CodeSandboxTest(unittest.TestCase):
    def test_docker_hardening_flags(self):
        command, name = docker_command(Path("."), "scipal-app:latest", "test_x", 30)
        text = " ".join(command)
        self.assertIn("--network none", text)
        self.assertIn("--read-only", text)
        self.assertIn("--cap-drop ALL", text)
        self.assertIn("--security-opt no-new-privileges", text)
        self.assertIn("--user 65534:65534", text)
        self.assertIn("--memory 512m", text)
        self.assertIn("--pids-limit 128", text)
        self.assertIn("test_x", text)
        self.assertTrue(name.startswith("scipal-sandbox-"))

    def test_proposal_hash_is_order_independent(self) -> None:
        left = [{"path": "b.py", "content": "b"}, {"path": "a.py", "content": "a"}]
        right = [{"path": "a.py", "content": "a"}, {"path": "b.py", "content": "b"}]
        self.assertEqual(proposal_sha256(left), proposal_sha256(right))

    def test_artifact_hash_is_order_independent(self) -> None:
        left = [{"path": "b.txt", "sha256": "b"}, {"path": "a.txt", "sha256": "a"}]
        right = [{"path": "a.txt", "sha256": "a"}, {"path": "b.txt", "sha256": "b"}]
        self.assertEqual(artifacts_sha256(left), artifacts_sha256(right))

    def test_artifact_mount(self):
        command, _ = docker_command(Path("."), "scipal-app:latest", "test_x", 30, Path("D:/tmp/artifacts"))
        text = " ".join(command)
        self.assertIn("/artifacts:rw", text)
        self.assertIn("SCIPAL_ARTIFACT_DIR=/artifacts", text)


if __name__ == "__main__":
    unittest.main()
