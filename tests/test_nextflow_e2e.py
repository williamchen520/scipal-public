"""Optional real Nextflow E2E; skipped unless SCIPAL_NEXTFLOW_E2E=1."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from tests.support.env_gate import env_gated
from pathlib import Path

from services.runtime.process_job import run_job
from scripts.test_resources import docker_container_name, docker_project_name

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "nextflow"


@env_gated(
    os.environ.get("SCIPAL_NEXTFLOW_E2E") == "1" and shutil.which("docker"),
    "set SCIPAL_NEXTFLOW_E2E=1 and install Docker to run the real Nextflow E2E",
)
class NextflowE2ETest(unittest.TestCase):
    def test_minimal_pipeline_through_launcher(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            shutil.copy2(FIXTURES / "hello.nf", job / "hello.nf")
            shutil.copy2(FIXTURES / "params.json", job / "params.json")
            container = docker_container_name("nextflow")
            command = [
                "docker", "run", "--rm",
                "--name", container,
                "--label", f"scipal.test.project={docker_project_name()}",
                "-v", f"{job}:/work", "-w", "/work",
                "nextflow/nextflow:24.10.4",
                "nextflow", "run", "hello.nf", "-params-file", "params.json",
                "-work-dir", "work", "-ansi-log", "false",
            ]
            (job / "job.json").write_text(json.dumps({"command": command, "status": "queued"}), encoding="utf-8")
            self.assertEqual(run_job(job), 0)
            self.assertEqual(json.loads((job / "job.json").read_text())["status"], "completed")
            self.assertEqual(json.loads((job / "result.json").read_text())["error_code"], "")


if __name__ == "__main__":
    unittest.main()
