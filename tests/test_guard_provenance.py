"""Guard vocabulary provenance tests."""

from __future__ import annotations

import unittest

from services.quality.lexicon import LEXICON_MANIFEST, Lexicon, load_manifest


class GuardProvenanceTests(unittest.TestCase):
    def test_manifest_has_sources_and_hashes(self) -> None:
        manifest = load_manifest()
        self.assertTrue(LEXICON_MANIFEST.exists())
        self.assertTrue(manifest["version"].startswith("guard-lexicon-"))
        self.assertGreaterEqual(len(manifest["sources"]), 3)
        for source in manifest["sources"]:
            self.assertEqual(len(source["sha256"]), 64)

    def test_lexicon_exposes_manifest(self) -> None:
        lexicon = Lexicon.load_all()
        self.assertEqual(lexicon.manifest.get("version"), load_manifest().get("version"))


if __name__ == "__main__":
    unittest.main()
