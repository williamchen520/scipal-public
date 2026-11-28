"""P3.4 paper-library semantics."""

from __future__ import annotations

import unittest

from services.imports.libraries import PAPER_LIBRARY_ID, resolve_library_id


class ImportLibraryTests(unittest.TestCase):
    def test_legacy_placeholders_map_to_paper_library(self) -> None:
        self.assertEqual(resolve_library_id("lib_default"), PAPER_LIBRARY_ID)
        self.assertEqual(resolve_library_id("lib_scipal_self"), PAPER_LIBRARY_ID)
        self.assertEqual(resolve_library_id(""), PAPER_LIBRARY_ID)

    def test_explicit_library_is_preserved(self) -> None:
        self.assertEqual(resolve_library_id("lib_custom"), "lib_custom")


if __name__ == "__main__":
    unittest.main()
