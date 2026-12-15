"""P1-4: execution data/workspace policy."""

from __future__ import annotations

import unittest

from services.runtime.bio_runner import RunRequest
from services.runtime.data_policy import ExecutionPolicyError, validate_run_request


def request(**overrides):
    data = {
        "run_id": "r1", "workspace_id": "ws_1", "experiment_id": "e1",
        "tool_id": "rnaseq.qc", "tool_version": "1.0.0",
        "engine_ref": "nextflow:nf-core/rnaseq@3.28.0",
        "image_digest": "sha256:" + "a" * 64,
        "container_image": "registry.example/rnaseq@sha256:" + "a" * 64,
        "parameter_set_id": "ps", "parameter_version": "v1",
        "idempotency_key": "i1",
    }
    data.update(overrides)
    return RunRequest(**data)


def tool(**overrides):
    data = {
        "workspace_id": "ws_1", "status": "active", "version": "1.0.0",
        "engine_ref": "nextflow:nf-core/rnaseq@3.28.0",
        "image_digest": "sha256:" + "a" * 64,
        "container_image": "registry.example/rnaseq@sha256:" + "a" * 64,
        "resource_profile": {"data_class": "raw", "network": False, "cloud": False},
    }
    data.update(overrides)
    return data


class DataPolicyTest(unittest.TestCase):
    def test_registered_tool_passes(self):
        validate_run_request(request(), tool())

    def test_missing_tool_rejected(self):
        with self.assertRaises(ExecutionPolicyError):
            validate_run_request(request(), None)

    def test_workspace_and_digest_locked(self):
        with self.assertRaises(ExecutionPolicyError):
            validate_run_request(request(), tool(workspace_id="other"))
        with self.assertRaises(ExecutionPolicyError):
            validate_run_request(request(), tool(image_digest="sha256:" + "b" * 64))

    def test_raw_cannot_use_network_or_cloud(self):
        with self.assertRaises(ExecutionPolicyError):
            validate_run_request(request(), tool(resource_profile={"data_class": "raw", "network": True}))
        with self.assertRaises(ExecutionPolicyError):
            validate_run_request(request(), tool(resource_profile={"data_class": "raw", "cloud": True}))

    def test_public_tool_cannot_accept_raw_input(self):
        with self.assertRaises(ExecutionPolicyError):
            validate_run_request(request(), tool(resource_profile={"data_class": "public"}))

    def test_public_input_may_use_cloud(self):
        validate_run_request(
            request(data_class="public"),
            tool(resource_profile={"data_class": "public", "cloud": True}),
        )

    def test_inactive_tool_rejected(self):
        with self.assertRaises(ExecutionPolicyError):
            validate_run_request(request(), tool(status="retired"))


if __name__ == "__main__":
    unittest.main()
