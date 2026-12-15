"""P0-5: versioned tool registry."""

from __future__ import annotations

import unittest

from services.experiments.tool_registry import (
    ToolRegistry,
    ToolRegistryError,
    ToolSpec,
)


def spec(**overrides):
    data = {
        "tool_id": "rnaseq.qc",
        "version": "1.2.0",
        "name": "RNA-seq QC",
        "description": "Mapping and library QC",
        "engine_ref": "nextflow:nf-core/rnaseq@3.28.0",
        "image_digest": "sha256:" + "a" * 64,
    }
    data.update(overrides)
    return ToolSpec(**data)


class FakeStore:
    def __init__(self):
        self.items = {}

    def save(self, workspace_id, tool_spec, *, actor=""):
        key = (workspace_id, tool_spec.tool_id, tool_spec.version)
        self.items[key] = tool_spec.to_dict()
        return self.items[key]

    def get(self, workspace_id, tool_id, version):
        return self.items.get((workspace_id, tool_id, version))

    def list(self, workspace_id, status=""):
        values = [value for (workspace, _tool, _version), value in self.items.items() if workspace == workspace_id]
        if status:
            values = [value for value in values if value["status"] == status]
        return values


class ToolRegistryTest(unittest.TestCase):
    def test_tool_spec_requires_immutable_image(self):
        with self.assertRaises(ToolRegistryError):
            spec(image_digest="latest")
        with self.assertRaises(ToolRegistryError):
            spec(version="v1")
        with self.assertRaises(ToolRegistryError):
            spec(container_image="registry.example/rnaseq@sha256:" + "b" * 64)

    def test_register_and_resolve(self):
        store = FakeStore()
        registry = ToolRegistry(store)
        saved = registry.register("ws_1", spec(), actor="human")
        self.assertEqual(saved["tool_id"], "rnaseq.qc")
        self.assertEqual(registry.get("ws_1", "rnaseq.qc", "1.2.0")["image_digest"], "sha256:" + "a" * 64)
        self.assertEqual(len(registry.list("ws_1", "active")), 1)

    def test_register_requires_workspace(self):
        with self.assertRaises(ToolRegistryError):
            ToolRegistry(FakeStore()).register("", spec())

    def test_migration_contains_tool_contract(self):
        from pathlib import Path
        text = Path("deploy/sql/109_bio_tool_registry.sql").read_text(encoding="utf-8")
        for field in ("image_digest", "parameter_schema", "qc_contract", "resource_profile"):
            self.assertIn(field, text)
        image_lock = Path("deploy/sql/112_nextflow_image_lock.sql").read_text(encoding="utf-8")
        self.assertIn("container_image", image_lock)


if __name__ == "__main__":
    unittest.main()
