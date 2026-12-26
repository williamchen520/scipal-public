from __future__ import annotations

import unittest
from unittest import mock

from services.claims import pg_write


class ClaimsPGWriteTests(unittest.TestCase):
    def test_add_evidence(self):
        with mock.patch.object(pg_write.pg_read, "get_claim", return_value={"claim_id": "c1"}):
            with mock.patch.object(
                pg_write,
                "_sentence",
                return_value={"paper_id": "p1", "text": "quote"},
            ):
                with mock.patch.object(pg_write.pg_writes, "add_evidence") as write:
                    with mock.patch.object(
                        pg_write.pg_read, "get_claim", return_value={"claim_id": "c1", "evidence": []}
                    ):
                        result = pg_write.add_evidence("c1", "s1", "supports")
        self.assertEqual(result["claim_id"], "c1")
        write.assert_called_once()

    def test_decide_requires_formal(self):
        card = {"claim_id": "c1", "claim_text": "x", "scope": "formal", "evidence": [{"relation": "supports"}]}
        with mock.patch.object(pg_write.pg_read, "get_claim", return_value=card):
            with mock.patch(
                "services.claims.pg_write.formal_gate",
                return_value={"ok": True, "checks": {}, "arbitration_state": "none"},
            ):
                with mock.patch.object(pg_write.pg_writes, "update_claim") as write:
                    pg_write.decide("c1", "accept")
        write.assert_called_once()

    def test_accept_opens_arbitration_once(self):
        card = {"claim_id": "c1", "claim_text": "x", "scope": "formal", "evidence": [{"relation": "supports"}, {"relation": "opposes"}]}
        with mock.patch.object(pg_write.pg_read, "get_claim", return_value=card):
            with mock.patch(
                "services.claims.pg_write.formal_gate",
                return_value={"ok": False, "arbitration_required": True, "checks": {}, "arbitration_state": "none"},
            ):
                with mock.patch(
                    "services.arbitration.service.ArbitrationService.ensure_claim_case"
                ) as open_case:
                    with self.assertRaises(ValueError):
                        pg_write.decide("c1", "accept")
        open_case.assert_called_once()

    def test_invalid_relation(self):
        with self.assertRaises(ValueError):
            pg_write.add_evidence("c1", "s1", "bad")

    def test_sentence_falls_back_to_core(self):
        class Connection:
            def __init__(self, row):
                self.row = row
                self.closed = False

            def execute(self, *args, **kwargs):
                return self

            def fetchone(self):
                return self.row

            def close(self):
                self.closed = True

        with mock.patch(
            "services.db.pg_pool.corpus_connection",
            return_value=Connection(None),
        ), mock.patch(
            "services.claims.pg_write.pg_connection",
            return_value=Connection(
                {"sentence_id": "s1", "paper_id": "p1", "text": "quote"}
            ),
        ):
            row = pg_write._sentence("s1")
        self.assertEqual(row["paper_id"], "p1")


if __name__ == "__main__":
    unittest.main()
