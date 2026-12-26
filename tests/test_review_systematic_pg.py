"""PostgreSQL systematic-review behavior tests.

These run in the PostgreSQL E2E environment:

    python scripts/local_pg_e2e.py --tests tests.test_review_systematic_pg
"""

from __future__ import annotations

import os
import unittest
from tests.support.env_gate import env_gated

from services.review import pg_report, pg_systematic, risk_of_bias


DSN = os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN")


@env_gated(DSN, "PostgreSQL DSN not configured")
class SystematicReviewPGTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.project_ids: list[str] = []

    def setUp(self) -> None:
        self.project_id = pg_systematic.create_project(
            "PG review test",
            "hepatocellular carcinoma",
            {"intervention": "ICI rechallenge"},
            owner="pg_owner",
        )
        self.__class__.project_ids.append(self.project_id)
        pg_systematic.add_member(self.project_id, "pg_member", "reviewer")
        pg_systematic.add_papers(self.project_id, ["p1", "p2", "p3"])

    @classmethod
    def tearDownClass(cls) -> None:
        if not DSN:
            return
        import psycopg

        tables = (
            "review_projects",
            "review_project_members",
            "review_project_papers",
            "screening_decisions",
            "adjudications",
            "review_events",
            "review_webhooks",
            "evidence_rows",
            "risk_of_bias",
        )
        with psycopg.connect(DSN, autocommit=True) as pg:
            pg.execute("SET search_path TO systematic, public")
            for project_id in cls.project_ids:
                for table in tables:
                    pg.execute(
                        f"DELETE FROM {table} WHERE project_id = %s",
                        (project_id,),
                    )

    def test_project_members_and_access(self) -> None:
        project = pg_systematic.get_project(self.project_id)
        self.assertEqual(project["name"], "PG review test")
        self.assertEqual(project["pico"]["intervention"], "ICI rechallenge")
        self.assertTrue(pg_systematic.can_access(self.project_id, "pg_owner"))
        self.assertTrue(pg_systematic.can_access(self.project_id, "pg_member"))
        self.assertFalse(pg_systematic.can_access(self.project_id, "stranger"))
        self.assertIn(
            {"member": "pg_member", "role": "reviewer"},
            pg_systematic.members(self.project_id),
        )

    def test_screening_prisma_and_adjudication(self) -> None:
        pg_systematic.screen(self.project_id, "p1", "include", "meets criteria")
        pg_systematic.screen(self.project_id, "p2", "exclude", "wrong population")
        counts = pg_systematic.prisma(self.project_id)
        self.assertEqual(counts["identified"], 3)
        self.assertEqual(counts["included"], 1)
        self.assertEqual(counts["excluded"], 1)
        self.assertEqual(counts["pending"], 1)

        pg_systematic.adjudicate(self.project_id, "p2", "include", "resolved", "editor")
        counts = pg_systematic.prisma(self.project_id)
        self.assertEqual(counts["included"], 2)
        self.assertEqual(counts["excluded"], 0)

    def test_conflicts_and_events(self) -> None:
        pg_systematic.screen(
            self.project_id, "p3", "include", reviewer="alice", stage="full_text"
        )
        pg_systematic.screen(
            self.project_id, "p3", "exclude", reviewer="bob", stage="full_text"
        )
        conflicts = pg_systematic.conflicts(self.project_id, stage="full_text")
        self.assertTrue(any(item["paper_id"] == "p3" for item in conflicts))
        pg_systematic.log_event(
            self.project_id, "alice", "screening", "p3", "conflict"
        )
        events = pg_systematic.list_events(self.project_id)
        self.assertEqual(events[0]["action"], "screening")
        self.assertEqual(events[0]["target"], "p3")

    def test_evidence_roundtrip(self) -> None:
        pg_systematic.add_evidence(
            self.project_id,
            "p1",
            {
                "design": "RCT",
                "sample_size": "120",
                "intervention": "drug",
                "comparator": "placebo",
                "outcomes": "OS",
                "effect": "HR 0.65",
                "source_sentence": "OS improved",
            },
        )
        rows = pg_systematic.list_evidence(self.project_id)
        self.assertEqual(rows[-1]["paper_id"], "p1")
        self.assertEqual(rows[-1]["design"], "RCT")
        csv_text = pg_systematic.evidence_csv(self.project_id)
        self.assertIn("HR 0.65", csv_text)

    def test_reports_render(self) -> None:
        brief = pg_report.build_brief(self.project_id)
        self.assertIn("PG review test", brief)
        html = pg_report.render_html(self.project_id)
        self.assertIn("PG review test", html)
        self.assertEqual(risk_of_bias.list_rows_pg(self.project_id), [])


if __name__ == "__main__":
    unittest.main()
