"""S2.0: HybridSearch falls back to PG when Chroma is missing."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from services.search.hybrid_search import HybridSearch


class HybridPgFallbackTests(unittest.TestCase):
    def test_missing_pgvector_backend_fails_fast(self) -> None:
        with mock.patch.dict(
            os.environ, {"SCIPAL_VECTOR_BACKEND": ""}, clear=False
        ):
            with self.assertRaises(RuntimeError):
                HybridSearch()


if __name__ == "__main__":
    unittest.main()
