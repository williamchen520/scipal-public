"""Tests for the deterministic governance preflight gate."""

from __future__ import annotations

import unittest

from scripts.check_governance_exceptions import validate_text
from scripts.governance_gate import check, format_block, main


def _exception_section(pr: int, reason: str) -> str:
    return (
        f"## 2026-12-27 — PR #{pr} policy check\n\n"
        "```text\n"
        f"PR: #{pr}\n"
        "base: dev\n"
        "approved_by: human (test)\n"
        "merge_method: squash\n"
        f"reason: {reason}\n"
        "local_evidence:\n  tests OK\n"
        "accepted_by_human: true\n"
        "```\n\n"
        "Follow-up:\n\n```text\nnone\n```\n"
    )


class GovernanceExceptionPolicyTests(unittest.TestCase):
    def test_legacy_actions_reason_through_cutoff_is_allowed(self) -> None:
        _, errors = validate_text(_exception_section(
            2214, "GitHub Actions billing/spending limit prevented checks"),
        )
        self.assertEqual(errors, [])

    def test_actions_quota_reason_after_cutoff_is_rejected(self) -> None:
        _, errors = validate_text(_exception_section(
            2215, "GitHub Actions quota prevented checks"), legacy_actions_reason_max_pr=2214,
        )
        self.assertTrue(any("GitHub Actions" in item for item in errors))

    def test_non_actions_exception_after_cutoff_is_allowed(self) -> None:
        _, errors = validate_text(_exception_section(
            2215, "protected gate change requires human approval"),
        )
        self.assertEqual(errors, [])


class GovernanceGateTests(unittest.TestCase):
    def test_physical_moat_is_blocked(self) -> None:
        result = check(paths=["services/db/pg_pool.py"])
        self.assertTrue(result["blocked"])
        self.assertIn("physical_moat", {hit["id"] for hit in result["triggers"]})

    def test_docs_only_is_allowed(self) -> None:
        result = check(paths=["docs/README.md"])
        self.assertFalse(result["blocked"])

    def test_contract_change_is_blocked(self) -> None:
        result = check(paths=["routes/papers.py"])
        self.assertTrue(result["blocked"])
        self.assertIn("contract_lock", {hit["id"] for hit in result["triggers"]})

    def test_large_change_is_blocked(self) -> None:
        self.assertTrue(check(lines=301)["blocked"])
        self.assertFalse(check(lines=300)["blocked"])

    def test_confirmatory_experiment_is_blocked(self) -> None:
        result = check(paths=["eval/run.py"], ops=["confirmatory_experiment"])
        self.assertTrue(result["blocked"])
        self.assertIn("orthogonal_control", {hit["id"] for hit in result["triggers"]})

    def test_hard_cut_operation_is_blocked(self) -> None:
        result = check(ops=["hard_cut_500w"])
        self.assertTrue(result["blocked"])
        self.assertIn("dimensional_adaptation", {hit["id"] for hit in result["triggers"]})

    def test_warning_requires_human_approval_phrase(self) -> None:
        result = check(paths=["services/db/pg_pool.py"])
        message = format_block(result, plan="改连接", risk="可能串库")
        self.assertIn("批准执行", message)
        self.assertIn("物理护城河", message)

    def test_cli_exit_code_blocks(self) -> None:
        self.assertEqual(main(["--paths", "services/db/pg_pool.py", "--json"]), 2)



    def test_eval_path_alone_does_not_trigger_orthogonal_gate(self) -> None:
        result = check(paths=["eval/scifact_phase_c.py"])
        self.assertFalse(result["blocked"])


if __name__ == "__main__":
    unittest.main()
