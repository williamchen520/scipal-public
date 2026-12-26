"""PICO extraction."""

from __future__ import annotations

import unittest

from services.review import pico


class PicoTests(unittest.TestCase):
    def test_extract(self) -> None:
        text = (
            "Immune checkpoint inhibitor rechallenge in patients with hepatocellular carcinoma "
            "versus initial ICI; overall survival and ORR were assessed."
        )
        result = pico.extract(text)
        self.assertIn("hepatocellular carcinoma", result["population"].lower())
        self.assertTrue(result["intervention"])
        self.assertTrue(result["comparator"])
        self.assertTrue(result["outcome"])


if __name__ == "__main__":
    unittest.main()
