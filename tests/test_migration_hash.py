"""Generated hash normalization tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.migration_hash import canonical_sha256


class CanonicalHashTests(unittest.TestCase):
    def test_crlf_and_lf_hash_identically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lf = Path(tmp) / "lf.sql"
            crlf = Path(tmp) / "crlf.sql"
            lf.write_bytes(b"SELECT 1;\nSELECT 2;\n")
            crlf.write_bytes(b"SELECT 1;\r\nSELECT 2;\r\n")
            self.assertEqual(canonical_sha256(lf), canonical_sha256(crlf))


if __name__ == "__main__":
    unittest.main()
