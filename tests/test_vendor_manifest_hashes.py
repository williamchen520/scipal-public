"""P2-03: vendor manifest hashes must be computed from real file bytes."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

VENDOR = Path("frontend/vendor")


def _asset_path(name: str) -> Path:
    candidate = VENDOR / name
    if candidate.is_file():
        return candidate
    return Path(name)


class VendorManifestHashTests(unittest.TestCase):
    def test_every_asset_hash_matches_normalized_bytes(self) -> None:
        manifest = json.loads((VENDOR / "vendor-manifest.json").read_text(encoding="utf-8"))
        for asset in manifest["assets"]:
            path = _asset_path(asset["name"])
            self.assertTrue(path.is_file(), asset["name"])
            normalized = path.read_bytes().replace(b"\r\n", b"\n")
            digest = hashlib.sha256(normalized).hexdigest()
            self.assertEqual(
                asset["sha256"], digest,
                f"{asset['name']} manifest hash is stale",
            )

    def test_gitattributes_normalizes_line_endings(self) -> None:
        text = Path(".gitattributes").read_text(encoding="utf-8")
        self.assertIn("text=auto", text)
        self.assertIn("*.mjs text eol=lf", text)


if __name__ == "__main__":
    unittest.main()
