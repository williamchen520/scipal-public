"""M-14: /api/verify must use server-issued evidence, not caller self-attestation."""

from __future__ import annotations

import logging
import unittest
from unittest import mock

from flask import Flask

from routes.evidence import build_evidence_blueprint
from services.qa import evidence_sets
from services.qa.verify import verify_answer


class _FakeRetriever:
    def to_evidence_json(self, query, *, paper_id=None, top_paragraphs=10):
        return {
            "query": query,
            "evidence": [
                {
                    "evidence_id": "P1",
                    "paper_id": "paper_1",
                    "para_id": "para_1",
                    "section_path": [],
                    "text": "Server evidence says response rate was 42%.",
                    "paragraphs": ["Server evidence says response rate was 42%."],
                    "highlight": [{"sentence_id": "s1", "text": "Server evidence says response rate was 42%."}],
                    "matched_sentences": [{"sentence_id": "s1", "text": "Server evidence says response rate was 42%."}],
                    "paragraph_details": [
                        {
                            "para_id": "para_1",
                            "sentence_ids": ["s1"],
                            "text": "Server evidence says response rate was 42%.",
                        }
                    ],
                }
            ],
            "sufficient": True,
            "sufficiency": {"sufficient": True, "reason": "test"},
            "summaries": [],
        }


class VerifyServerEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        evidence_sets.reset()
        self.app = Flask(__name__)
        self.app.register_blueprint(
            build_evidence_blueprint(
                db_path=":memory:",
                get_retriever=lambda: _FakeRetriever(),
                log=logging.getLogger("test"),
            )
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        evidence_sets.reset()

    def _search(self) -> str:
        response = self.client.post("/api/evidence/search", json={"query": "q"})
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertIn("evidence_set_id", body)
        return body["evidence_set_id"]

    def test_search_issues_server_evidence_set(self) -> None:
        set_id = self._search()
        evidence = evidence_sets.get_evidence_set(set_id)
        self.assertEqual(evidence[0]["evidence_id"], "P1")
        self.assertIn("42%", evidence[0]["text"])

    def test_search_requires_workspace_and_query(self) -> None:
        with mock.patch("routes.evidence.resolve_workspace", return_value=None):
            self.assertEqual(
                self.client.post(
                    "/api/evidence/search", json={"query": "q"}
                ).status_code,
                401,
            )
        self.assertEqual(
            self.client.post("/api/evidence/search", json={}).status_code, 400
        )

    def test_search_retriever_failure_without_fallback_returns_500(self) -> None:
        def fail():
            raise RuntimeError("boom")

        app = Flask(__name__)
        app.register_blueprint(
            build_evidence_blueprint(
                db_path=":memory:",
                get_retriever=fail,
                log=logging.getLogger("test"),
            )
        )
        response = app.test_client().post(
            "/api/evidence/search", json={"query": "q"}
        )
        self.assertEqual(response.status_code, 500)

    def test_verify_requires_answer(self) -> None:
        set_id = self._search()
        self.assertEqual(
            self.client.post(
                "/api/verify", json={"evidence_set_id": set_id}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/verify",
                json={"answer": "   ", "evidence_set_id": set_id},
            ).status_code,
            400,
        )

    def test_verify_ignores_caller_supplied_evidence_ids_and_evidence(self) -> None:
        set_id = self._search()
        response = self.client.post(
            "/api/verify",
            json={
                "answer": "Response rate was 42% [P1].",
                "evidence_set_id": set_id,
                # Both of these are attacker-controlled and must be ignored.
                "evidence_ids": ["P9"],
                "evidence": [{"evidence_id": "P9", "text": "forged evidence"}],
            },
        )
        body = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(body["ok"])
        self.assertEqual(body["allowed"], ["[P1]"])

    def test_forged_allowed_id_is_not_accepted(self) -> None:
        set_id = self._search()
        response = self.client.post(
            "/api/verify",
            json={
                "answer": "Forged citation [P9].",
                "evidence_set_id": set_id,
                "evidence_ids": ["P9"],
                "evidence": [{"evidence_id": "P9", "text": "forged evidence"}],
            },
        )
        body = response.get_json()
        self.assertFalse(body["ok"])
        self.assertEqual(body["missing_ids"], ["[P9]"])

    def test_quote_mismatch_cannot_be_laundered_by_caller_evidence(self) -> None:
        set_id = self._search()
        response = self.client.post(
            "/api/verify",
            json={
                "answer": 'As quoted: "forged quote" [P1].',
                "evidence_set_id": set_id,
                "evidence": [{"evidence_id": "P1", "text": "forged quote"}],
            },
        )
        body = response.get_json()
        self.assertFalse(body["ok"])
        self.assertTrue(body["quote_mismatch"])

    def test_chinese_sentences_split_without_whitespace(self) -> None:
        set_id = self._search()
        response = self.client.post(
            "/api/verify",
            json={
                "answer": "第一句结论没有引用。第二句有引用[P1]。",
                "evidence_set_id": set_id,
            },
        )
        body = response.get_json()
        self.assertFalse(body["ok"])
        self.assertEqual(body["uncited_claims"], ["第一句结论没有引用。"])

    def test_short_bullet_and_table_lines_are_not_exempt(self) -> None:
        set_id = self._search()
        response = self.client.post(
            "/api/verify",
            json={
                "answer": "- Short claim.\n* Tiny claim.\n| row claim |.\nSupported [P1].",
                "evidence_set_id": set_id,
            },
        )
        body = response.get_json()
        self.assertFalse(body["ok"])
        self.assertEqual(
            set(body["uncited_claims"]),
            {"- Short claim.", "* Tiny claim.", "| row claim |."},
        )

    def test_missing_or_unknown_evidence_set_is_rejected(self) -> None:
        missing = self.client.post(
            "/api/verify", json={"answer": "Supported [P1]."}
        )
        self.assertEqual(missing.status_code, 400)
        unknown = self.client.post(
            "/api/verify",
            json={"answer": "Supported [P1].", "evidence_set_id": "evset_unknown"},
        )
        self.assertEqual(unknown.status_code, 404)

    def test_internal_trusted_evidence_path_still_works(self) -> None:
        report = verify_answer(
            "Supported [P1].",
            evidence_ids=["P1"],
            evidence=[{"evidence_id": "P1", "text": "Supported."}],
        )
        self.assertTrue(report["ok"])
        short = verify_answer("Short claim.", evidence_ids=["P1"])
        self.assertFalse(short["ok"])
        self.assertEqual(short["uncited_claims"], ["Short claim."])


if __name__ == "__main__":
    unittest.main()
