"""Falsification cases for capability invariants without a dedicated test file."""

from __future__ import annotations

import unittest
from unittest import mock

from services.artifacts import kb_bundle, release, renditions
from services.evidence.reanchor import find_anchor
from scripts.capability_guard import load_manifest, route_set, validate as validate_capabilities


class _Rows:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows


class _AmbiguousCorpus:
    def execute(self, *_args, **_kwargs):
        return _Rows(
            [
                {
                    "sentence_id": "s1",
                    "paper_id": "paper_PMC1",
                    "text": "a uniquely long quote for testing",
                },
                {
                    "sentence_id": "s2",
                    "paper_id": "paper_PMC1",
                    "text": "a uniquely long quote for testing",
                },
            ]
        )


class CapabilityFalsifyTest(unittest.TestCase):
    def test_manifest_falsify_entries_resolve(self):
        errors, _warnings = validate_capabilities(load_manifest(), route_set())
        self.assertEqual(errors, [])

    def test_reanchor_does_not_guess_ambiguous_anchor(self):
        evidence = {
            "quote": "a uniquely long quote for testing",
            "paper_id": "paper_PMC1_xml",
        }
        self.assertIsNone(find_anchor(evidence, _AmbiguousCorpus()))

    def test_rendition_rejects_invalid_payload(self):
        with mock.patch.object(renditions, "get_manifest", return_value={"artifact_id": "a1"}), \
             mock.patch.object(renditions, "publication_record", return_value={"ok": True}), \
             mock.patch.object(renditions, "get_payload", return_value={"content": b"not-json"}):
            with self.assertRaises(ValueError):
                renditions.render_markdown("a1")

    def test_kb_bundle_requires_publication_gate(self):
        with mock.patch.object(kb_bundle, "get_manifest", return_value={"artifact_id": "a1"}), \
             mock.patch.object(kb_bundle, "publication_record", return_value={"ok": False}):
            with self.assertRaises(ValueError):
                kb_bundle.build_kb_bundle("a1")

    def test_release_requires_publication_gate(self):
        with mock.patch.object(release, "get_manifest", return_value={"artifact_id": "a1"}), \
             mock.patch.object(release, "publication_record", return_value={"ok": False}):
            with self.assertRaises(ValueError):
                release.approve_release("a1", target="external", note="reviewed")


if __name__ == "__main__":
    unittest.main()
