"""F-4: grounded refusal must initialize optional grounding fields."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from services.ai.rag_validator import RAGValidator
from services.qa.qa_service import QAService


class _Retriever:
    def retrieve(self, question, **kwargs):
        return {
            "paragraphs": [
                {"para_id": "p1", "paper_id": "paper1", "text": "Evidence paragraph."}
            ],
            "figures": [],
            "papers": [],
            "parent_contexts": [
                {"para_id": "p1", "paper_id": "paper1", "text": "Evidence paragraph."}
            ],
        }

    def envelope_from_result(self, question, env):
        return "Evidence paragraph. This text is not relevant to the answer."


class _LLM:
    provider = "ollama"
    model = "test-model"

    def chat(self, **kwargs):
        return "This answer is not supported by the evidence."


class GroundedRefusalTests(unittest.TestCase):
    def test_refusal_initializes_optional_grounding_fields(self) -> None:
        service = object.__new__(QAService)
        service.retriever = _Retriever()
        service.top_paragraphs = 5
        service.top_figures = 1
        service.temperature = 0.0
        service._llm = _LLM()
        service.validator = RAGValidator(coverage_threshold=0.8)
        env = {
            "SCIPAL_GROUNDED_ANSWER": "1",
            "SCIPAL_SEMANTIC_GROUNDING": "",
            "SCIPAL_LLM_GROUNDING": "",
            "SCIPAL_DOMAIN_REFUSAL": "",
        }
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "services.qa.grounding.check_grounding",
            return_value={"grounded": False, "support": 0.0},
        ):
            result = service.ask("What is the evidence?")
        self.assertTrue(result["refused"])
        self.assertEqual(result["answer_status"], "insufficient")
        self.assertEqual(result["citations"], [])
        self.assertIsNone(result["semantic_grounding"])
        self.assertIsNone(result["llm_grounding"])
        self.assertNotIn("error", result)


if __name__ == "__main__":
    unittest.main()
