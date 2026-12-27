"""Audit chain-head external anchor tests."""

from __future__ import annotations

import unittest

from scripts.audit_chain_anchor import build_anchor


class AuditChainAnchorTests(unittest.TestCase):
    def test_anchor_sorts_workspaces_and_digests_heads(self) -> None:
        anchor = build_anchor(
            [
                {
                    "workspace_id": "ws_b",
                    "ok": True,
                    "head": "b" * 64,
                    "events": 2,
                    "checked": 2,
                    "skipped_legacy": 0,
                },
                {
                    "workspace_id": "ws_a",
                    "ok": True,
                    "head": "a" * 64,
                    "events": 1,
                    "checked": 1,
                    "skipped_legacy": 0,
                },
            ],
            version="V33.97",
            commit="c" * 40,
            generated_at="2026-12-27T00:00:00+00:00",
        )
        self.assertTrue(anchor["ok"])
        self.assertEqual(
            [item["workspace_id"] for item in anchor["workspaces"]],
            ["ws_a", "ws_b"],
        )
        self.assertEqual(anchor["workspaces"][0]["head"], "a" * 64)
        self.assertEqual(len(anchor["manifest_sha256"]), 64)

    def test_broken_chain_makes_anchor_not_ok(self) -> None:
        anchor = build_anchor(
            [{"workspace_id": "ws_a", "ok": False, "broken_at": 2, "reason": "hash_mismatch"}],
            version="V33.97",
            commit="c" * 40,
            generated_at="2026-12-27T00:00:00+00:00",
        )
        self.assertFalse(anchor["ok"])
        self.assertEqual(anchor["workspaces"][0]["broken_at"], 2)


if __name__ == "__main__":
    unittest.main()
