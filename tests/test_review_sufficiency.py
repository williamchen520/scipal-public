"""Evidence sufficiency policy."""

import unittest

from services.review.sufficiency_gate import evaluate, precheck, query_coverage


class SufficiencyTest(unittest.TestCase):
    def test_accepts_supported_review(self) -> None:
        self.assertTrue(evaluate({"verified": 10, "pass_rate": 0.7}).ok)

    def test_precheck_rejects_thin_corpus(self) -> None:
        self.assertFalse(precheck([]).ok)

    def test_query_coverage(self) -> None:
        best, _ = query_coverage(
            [{"text": "diabetic panvascular disease outcomes"}],
            "diabetic panvascular disease",
        )
        self.assertEqual(best, 1.0)
        low, _ = query_coverage([{"text": "unrelated text"}], "diabetic panvascular disease")
        self.assertEqual(low, 0.0)

    def test_precheck_rejects_case_heavy_corpus(self) -> None:
        from types import SimpleNamespace

        cards = [
            SimpleNamespace(paper_id=f"paper_{i}", paper_type="case_report")
            for i in range(3)
        ]
        self.assertFalse(precheck(cards).ok)

    def test_rejects_low_support(self) -> None:
        result = evaluate({"verified": 2, "pass_rate": 0.2})
        self.assertFalse(result.ok)
        self.assertGreaterEqual(len(result.reasons), 2)


if __name__ == "__main__":
    unittest.main()
