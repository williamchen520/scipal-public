"""Citation verifier must support full LLM coverage."""

import unittest

from services.review.citation_verifier import CitationVerifier


class CitationVerifyAllTest(unittest.TestCase):
    def test_explicit_flag(self) -> None:
        self.assertTrue(CitationVerifier(llm_client=None, verify_all=True).verify_all)

    def test_default_is_off(self) -> None:
        self.assertFalse(CitationVerifier(llm_client=None).verify_all)


if __name__ == "__main__":
    unittest.main()
