import os
import unittest
from tests.support.env_gate import env_gated

from services.proposals.drafts import validate_evidence_tree


class ProposalTreeValidationTest(unittest.TestCase):
    def test_literature_tree(self):
        tree = {"source_kind": "literature", "document_id": "d1", "anchor": {"char_start": 0, "char_end": 3}}
        self.assertEqual(validate_evidence_tree(tree), tree)

    def test_rejects_plain_text(self):
        with self.assertRaises(ValueError):
            validate_evidence_tree({"text": "plain"})


@env_gated(os.environ.get("SCIPAL_PROPOSAL_TEST_DB"), "explicit proposal test DB not configured")
class ProposalSubmitTest(unittest.TestCase):
    def test_submit_is_idempotent_in_transaction(self):
        from services.db.pg_pool import core_connection
        from services.proposals.drafts import create_draft, submit_draft

        tree = {
            "source_kind": "literature",
            "document_id": "doc_test",
            "section_path": ["Results"],
            "anchor": {"kind": "literature", "char_start": 0, "char_end": 20},
            "source_marker": {"parser": "test"},
        }
        with core_connection() as conn:
            draft = create_draft(
                claim_id="claim_hcc_triple_os", title="stage2 test", claim_text="t",
                claim_type="other", evidence_root_id="root_test", evidence_tree=tree, conn=conn,
            )
            first = submit_draft(draft["draft_id"], conn=conn)
            second = submit_draft(draft["draft_id"], conn=conn)
            self.assertEqual(first["proposal"]["state"], "pending_review")
            self.assertFalse(first["replayed"])
            self.assertTrue(second["replayed"])
            conn.rollback()


if __name__ == "__main__":
    unittest.main()
