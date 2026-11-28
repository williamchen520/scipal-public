import unittest

from services.claims.disposition import normalize_choice


class ClaimDispositionTest(unittest.TestCase):
    def test_valid_choices(self):
        for value in ("A", "b", " C "):
            self.assertIn(normalize_choice(value), {"A", "B", "C"})

    def test_invalid_choice(self):
        with self.assertRaises(ValueError):
            normalize_choice("")


if __name__ == "__main__":
    unittest.main()
