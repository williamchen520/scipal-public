import os
import unittest
from tests.support.env_gate import env_gated
from uuid import uuid4

from services.proposals.worker import next_status


class RegenerationPolicyTest(unittest.TestCase):
    def test_retry_until_max(self):
        self.assertEqual(next_status(0, 3), "queued")
        self.assertEqual(next_status(2, 3), "queued")
        self.assertEqual(next_status(3, 3), "dead")


@env_gated(os.environ.get("SCIPAL_PROPOSAL_TEST_DB"), "explicit proposal test DB not configured")
class RegenerationWorkerDbTest(unittest.TestCase):
    def test_run_once_creates_one_draft_in_transaction(self):
        from services.db.pg_pool import core_connection
        from services.db.tenant_pilot import set_search_path
        from services.proposals.worker import run_once

        with core_connection() as conn:
            set_search_path(conn, "claims")
            pid = uuid4()
            root = pid
            conn.execute("""INSERT INTO claim_proposals
                (proposal_id,workspace_id,claim_id,root_proposal_id,version_no,origin,state,title,claim_text,claim_type,evidence_root_id,evidence_tree,evidence_hash,evidence_source_kind,review_note,created_by)
                VALUES (%s,'ws_default','claim_test',%s,1,'initial','rejected','t','t','other','root',%s::jsonb,'h','literature','because','tester')""", (pid, root, '{"source_kind":"literature","document_id":"doc","anchor":{"char_start":0,"char_end":1}}'))
            conn.execute("""INSERT INTO proposal_evidence(evidence_id,proposal_id,workspace_id,root_node_id,source_kind,document_id,anchor,tree_json,tree_hash)
                VALUES (%s,%s,'ws_default','root','literature','doc','{}','{}','h')""", (uuid4(), pid))
            conn.execute("""INSERT INTO regeneration_tasks(task_id,workspace_id,parent_proposal_id,status,evidence_snapshot_hash) VALUES (%s,'ws_default',%s,'queued','h')""", (uuid4(), pid))
            result = run_once("test", conn=conn)
            self.assertIsNotNone(result)
            count = conn.execute("SELECT count(*) AS n FROM proposal_drafts WHERE parent_proposal_id=%s", (pid,)).fetchone()["n"]
            self.assertEqual(count, 1)
            conn.rollback()


if __name__ == "__main__":
    unittest.main()
