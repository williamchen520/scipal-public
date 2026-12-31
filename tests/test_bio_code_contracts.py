"""BioAgent code capability contracts and local provider tests."""
from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from services.agents.bio_code import (
    BioCodeCapability,
    CodeAnalysisRequest,
    CodeArtifact,
    CodeAuthoringError,
    CodeAuthoringRequest,
    CodeRepairRequest,
    CodeProposal,
    LocalCodeAuthoringProvider,
    build_code_authoring_provider,
)

HITS = [{
    "unit_id": "u1",
    "symbol_name": "normalize",
    "path": "src/a.py",
    "start_line": 1,
    "end_line": 2,
    "snippet": "def normalize(x):\n    return x",
    "ref": "v1",
    "package_version": "1.0",
}]


def fake_search(query: str, top_k: int):
    return HITS


class BioCodeContractTest(unittest.TestCase):
    def test_authoring_requires_sandbox_tests_and_review(self):
        with self.assertRaises(CodeAuthoringError):
            BioCodeCapability(
                role="author", sandbox_required=False,
                tests_required=True, review_required=True,
            )

    def test_capability_round_trip(self):
        capability = BioCodeCapability.from_dict({
            "role": "author",
            "languages": ["python", "r", "nextflow"],
            "providers": ["local_model"],
        })
        self.assertEqual(capability.can_author_code, True)
        self.assertEqual(
            capability.to_dict()["languages"], ["python", "r", "nextflow"]
        )

    def test_capability_architecture_diagnostics_round_trip(self):
        capability = BioCodeCapability.from_dict({
            "can_check_architecture": True,
            "diagnostic_providers": ["archify_artifact"],
        })
        self.assertTrue(capability.can_check_architecture)
        self.assertEqual(
            capability.to_dict()["diagnostic_providers"], ["archify_artifact"]
        )

    def test_artifact_requires_review_before_freeze(self):
        with self.assertRaises(CodeAuthoringError):
            CodeArtifact(
                proposal_id="prop_1",
                code_digest="sha256:" + "a" * 64,
                status="frozen",
            )

    def test_local_provider_proposes_with_code_rag_evidence(self):
        completion = json.dumps({
            "summary": "adds normalize",
            "files": [{
                "path": "src/a.py",
                "content": "def normalize(x):\n    return x\n",
            }],
            "citations": ["E1"],
        })
        provider = LocalCodeAuthoringProvider(
            fake_search, lambda system, user: completion,
            provider="local_model", model="test-model",
        )
        proposal = provider.propose(CodeAuthoringRequest(
            task="add normalize", target_paths=("src/a.py",),
            base_snapshot="snap_1",
        ))
        self.assertIsInstance(proposal, CodeProposal)
        self.assertEqual(proposal.status, "proposed")
        self.assertEqual(proposal.provider, "local_model")
        self.assertEqual(proposal.model, "test-model")
        self.assertEqual(proposal.files[0]["path"], "src/a.py")
        self.assertIn("not written", proposal.note)

    def test_local_provider_analyzes_with_evidence(self):
        provider = LocalCodeAuthoringProvider(
            fake_search, lambda system, user: "{}",
            provider="local_model",
        )
        analysis = provider.analyze(CodeAnalysisRequest(target="normalize"))
        self.assertEqual(analysis.target, "normalize")
        self.assertEqual(analysis.package_version, "1.0")
        self.assertEqual(analysis.evidence_refs[0]["id"], "E1")

    def test_local_provider_proposal_includes_effective_parameters(self):
        completion = json.dumps({
            "summary": "adds qc script",
            "files": [{
                "path": "scripts/qc.py",
                "content": (
                    "import argparse\n"
                    "THRESHOLD = 0.05\n"
                    "parser = argparse.ArgumentParser()\n"
                    "parser.add_argument('--min-genes', type=int, default=200)\n"
                ),
            }],
            "citations": ["E1"],
            "parameter_facts": [
                {
                    "name": "threads",
                    "type": "integer",
                    "default": 4,
                    "evidence": "LLM inferred worker threads",
                },
                {
                    "name": "min_genes",
                    "type": "integer",
                    "default": 999,
                    "evidence": "LLM duplicate should lose",
                },
            ],
        })
        provider = LocalCodeAuthoringProvider(
            fake_search, lambda system, user: completion,
        )
        proposal = provider.propose(CodeAuthoringRequest(
            task="add qc script", target_paths=("scripts/qc.py",),
        ))
        self.assertIn("min_genes", proposal.critical_parameters)
        self.assertIn("THRESHOLD", proposal.hidden_critical)
        self.assertTrue(proposal.parameter_digest.startswith("sha256:"))
        self.assertTrue(proposal.critical_parameter_digest.startswith("sha256:"))
        self.assertTrue(proposal.code_digest.startswith("sha256:"))
        self.assertTrue(proposal.environment_digest.startswith("sha256:"))
        self.assertTrue(proposal.evidence_digest.startswith("sha256:"))
        self.assertTrue(proposal.evidence_refs)
        parameters = {item["name"]: item for item in proposal.parameters}
        self.assertEqual(parameters["threads"]["origin"], "inferred")
        self.assertEqual(parameters["threads"]["confidence"], 0.4)
        self.assertEqual(parameters["min_genes"]["source"], "cli")
        self.assertEqual(parameters["min_genes"]["default"], 200)

    def test_propose_tests_accepts_test_only_file(self):
        completion = json.dumps({
            "summary": "adds normalize tests",
            "files": [{
                "path": "tests/test_normalize.py",
                "content": "def test_normalize():\n    assert True\n",
            }],
            "citations": ["E1"],
        })
        provider = LocalCodeAuthoringProvider(
            fake_search, lambda system, user: completion,
        )
        proposal = provider.propose_tests(CodeAuthoringRequest(
            task="add normalize tests", target_paths=("tests/test_normalize.py",),
        ))
        self.assertEqual(proposal.files[0]["path"], "tests/test_normalize.py")

    def test_propose_tests_rejects_production_only_files(self):
        completion = json.dumps({
            "summary": "changes production code",
            "files": [{
                "path": "src/a.py",
                "content": "def normalize(x):\n    return x\n",
            }],
            "citations": ["E1"],
        })
        provider = LocalCodeAuthoringProvider(
            fake_search, lambda system, user: completion,
        )
        with self.assertRaises(CodeAuthoringError) as ctx:
            provider.propose_tests(CodeAuthoringRequest(task="add tests"))
        self.assertEqual(ctx.exception.code, "test_file_required")

    def test_repair_includes_failure_logs_in_task(self):
        completion = json.dumps({
            "summary": "fixes normalize",
            "files": [{
                "path": "src/a.py",
                "content": "def normalize(x):\n    return x\n",
            }],
            "citations": ["E1"],
        })
        provider = LocalCodeAuthoringProvider(
            fake_search, lambda system, user: completion,
        )
        proposal = provider.repair(CodeRepairRequest(
            task="fix normalize", logs="TypeError: x is None",
            target_paths=("src/a.py",),
        ))
        self.assertTrue(proposal.task.startswith("fix normalize"))
        self.assertIn("Failure logs:", proposal.task)
        self.assertEqual(proposal.files[0]["path"], "src/a.py")

    def test_repair_searches_with_original_task_and_keeps_logs_in_prompt(self):
        queries: list[str] = []
        prompts: list[str] = []
        completion = json.dumps({
            "summary": "fixes normalize",
            "files": [{
                "path": "src/a.py",
                "content": "def normalize(x):\n    return x\n",
            }],
            "citations": ["E1"],
        })

        def search(query: str, top_k: int):
            queries.append(query)
            return HITS

        def complete(system: str, user: str):
            prompts.append(user)
            return completion

        provider = LocalCodeAuthoringProvider(search, complete)
        proposal = provider.repair(CodeRepairRequest(
            task="fix normalize",
            logs="TypeError: x is None",
            target_paths=("src/a.py",),
        ))
        self.assertEqual(queries, ["fix normalize"])
        self.assertIn("Failure logs:", proposal.task)
        self.assertIn("TypeError: x is None", prompts[0])

    def test_empty_evidence_raises(self):
        provider = LocalCodeAuthoringProvider(
            lambda query, top_k: [], lambda system, user: "",
        )
        with self.assertRaises(CodeAuthoringError):
            provider.analyze(CodeAnalysisRequest(target="missing"))

    def test_build_provider_defaults_to_local_without_dsh(self):
        completion = json.dumps({
            "summary": "adds normalize",
            "files": [{
                "path": "src/a.py",
                "content": "def normalize(x):\n    return x\n",
            }],
            "citations": ["E1"],
        })
        with mock.patch.dict(os.environ, {
            "SCIPAL_BIO_CODE_PROVIDER": "",
            "SCIPAL_DSH_ACP_COMMAND": "",
        }):
            provider = build_code_authoring_provider(
                fake_search, lambda system, user: completion,
            )
        self.assertIsInstance(provider, LocalCodeAuthoringProvider)
        self.assertEqual(provider.provider, "local_model")
        proposal = provider.propose(CodeAuthoringRequest(
            task="add normalize", target_paths=("src/a.py",),
        ))
        self.assertEqual(proposal.files[0]["path"], "src/a.py")

    def test_build_provider_requires_explicit_dsh_selection(self):
        with mock.patch.dict(os.environ, {"SCIPAL_BIO_CODE_PROVIDER": "dsh"}):
            provider = build_code_authoring_provider(fake_search)
        self.assertEqual(provider.provider, "dsh")

    def test_local_provider_ignores_configured_but_unavailable_dsh(self):
        completion = json.dumps({
            "summary": "adds normalize",
            "files": [{
                "path": "src/a.py",
                "content": "def normalize(x):\n    return x\n",
            }],
            "citations": ["E1"],
        })
        with mock.patch.dict(os.environ, {
            "SCIPAL_BIO_CODE_PROVIDER": "",
            "SCIPAL_DSH_ACP_COMMAND": "dsh-not-installed-on-this-host",
        }):
            provider = build_code_authoring_provider(
                fake_search, lambda system, user: completion,
            )
        self.assertIsInstance(provider, LocalCodeAuthoringProvider)
        self.assertEqual(provider.provider, "local_model")
        proposal = provider.propose(CodeAuthoringRequest(
            task="add normalize", target_paths=("src/a.py",),
        ))
        self.assertEqual(proposal.files[0]["path"], "src/a.py")


if __name__ == "__main__":
    unittest.main()
