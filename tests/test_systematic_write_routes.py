"""Systematic review project write routes (pg_systematic mocked; non-gated)."""

from __future__ import annotations

import io
import unittest
from unittest import mock

from flask import Flask, g

from routes.systematic_review import build_systematic_review_blueprint


class SystematicWriteRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = Flask(__name__)
        self.app.register_blueprint(
            build_systematic_review_blueprint(
                db_path="unused", log=self.app.logger
            )
        )

        @self.app.before_request
        def _owner():
            g.owner = "alice"

        self.client = self.app.test_client()
        self.log_event = mock.patch(
            "routes.systematic_review.pg_systematic.log_event"
        ).start()
        self.notify = mock.patch(
            "routes.systematic_review.notifications.notify"
        ).start()
        self.addCleanup(mock.patch.stopall)

    def test_projects_create_requires_name_and_audits(self) -> None:
        self.assertEqual(
            self.client.post("/api/review-projects", json={}).status_code, 400
        )
        with mock.patch(
            "routes.systematic_review.pg_systematic.create_project",
            return_value="p1",
        ) as create:
            response = self.client.post(
                "/api/review-projects",
                json={
                    "name": "Review",
                    "field_text": "f",
                    "pico": {"p": "x"},
                },
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["project_id"], "p1")
        create.assert_called_once()
        self.log_event.assert_called()

    def test_papers_and_evidence_add(self) -> None:
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.get_project",
            return_value={"project_id": "p1"},
        ), mock.patch(
            "routes.systematic_review.pg_systematic.add_papers"
        ) as add_papers:
            papers = self.client.post(
                "/api/review-projects/p1/papers",
                json={"paper_ids": ["a", "b"]},
            )
        self.assertEqual(papers.status_code, 200)
        self.assertEqual(papers.get_json()["added"], 2)
        add_papers.assert_called_once_with("p1", ["a", "b"])
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.get_project",
            return_value={"project_id": "p1", "pico": {"p": "x"}},
        ), mock.patch(
            "routes.systematic_review.pg_systematic.project_papers",
            return_value=[{"paper_id": "a"}],
        ), mock.patch(
            "routes.systematic_review.evidence_rules.extract_evidence",
            return_value={"row": 1},
        ) as extract, mock.patch(
            "routes.systematic_review.pg_systematic.add_evidence"
        ) as add_evidence, mock.patch(
            "routes.systematic_review.pg_systematic.list_evidence",
            return_value=[{"paper_id": "a"}],
        ):
            evidence = self.client.post("/api/review-projects/p1/evidence")
        self.assertEqual(evidence.status_code, 200)
        self.assertEqual(evidence.get_json()["added"], 1)
        extract.assert_called_once()
        add_evidence.assert_called_once()

    def test_screen_and_adjudicate_validate_and_return_results(self) -> None:
        with mock.patch(
            "routes.systematic_review.require_human_action"
        ), mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ):
            self.assertEqual(
                self.client.post(
                    "/api/review-projects/p1/screen", json={}
                ).status_code,
                400,
            )
            self.assertEqual(
                self.client.post(
                    "/api/review-projects/p1/adjudicate", json={}
                ).status_code,
                400,
            )
        with mock.patch(
            "routes.systematic_review.require_human_action"
        ), mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.screen"
        ) as screen, mock.patch(
            "routes.systematic_review.pg_systematic.prisma",
            return_value={"screened": 1},
        ), mock.patch(
            "routes.systematic_review.pg_systematic.adjudicate"
        ) as adjudicate, mock.patch(
            "routes.systematic_review.pg_systematic.conflicts",
            return_value=[],
        ):
            screened = self.client.post(
                "/api/review-projects/p1/screen",
                json={"paper_id": "a", "decision": "include"},
            )
            adjudicated = self.client.post(
                "/api/review-projects/p1/adjudicate",
                json={"paper_id": "a", "decision": "include"},
            )
        self.assertEqual(screened.status_code, 200)
        self.assertEqual(screened.get_json()["screened"], 1)
        self.assertEqual(adjudicated.status_code, 200)
        self.assertEqual(adjudicated.get_json()["prisma"]["screened"], 1)
        screen.assert_called_once()
        adjudicate.assert_called_once()

    def test_pico_extract_and_missing_project(self) -> None:
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.get_project",
            return_value={"project_id": "p1"},
        ), mock.patch(
            "routes.systematic_review.pico.auto_pico_pg",
            return_value={"pico": {"x": 1}},
        ) as auto:
            response = self.client.post("/api/review-projects/p1/pico")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["pico"]["x"], 1)
        auto.assert_called_once()
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.get_project", return_value=None
        ):
            missing = self.client.post("/api/review-projects/p1/pico")
        self.assertEqual(missing.status_code, 404)

    def test_offline_endpoints_return_410(self) -> None:
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ):
            rob = self.client.post("/api/review-projects/p1/risk-of-bias")
        self.assertEqual(rob.status_code, 410)
        self.assertIn("FEATURE_OFFLINE_PG_ONLY", rob.get_json()["error"])
        imported = self.client.post("/api/review-projects/import")
        self.assertEqual(imported.status_code, 410)

    def test_from_watch_requires_run_id_and_imports(self) -> None:
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.get_project",
            return_value={"project_id": "p1"},
        ):
            missing = self.client.post(
                "/api/review-projects/p1/from-watch", json={}
            )
            self.assertEqual(missing.status_code, 400)
            with mock.patch(
                "routes.systematic_review.pg_systematic.add_from_watch",
                return_value=3,
            ) as add:
                ok = self.client.post(
                    "/api/review-projects/p1/from-watch",
                    json={"run_id": 5},
                )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["added"], 3)
        add.assert_called_once_with("p1", 5)

    def test_members_add_requires_owner(self) -> None:
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.get_project",
            return_value={"owner": "bob"},
        ):
            denied = self.client.post(
                "/api/review-projects/p1/members", json={"member": "bob"}
            )
        self.assertEqual(denied.status_code, 403)
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.pg_systematic.get_project",
            return_value={"owner": "alice"},
        ), mock.patch(
            "routes.systematic_review.pg_systematic.add_member"
        ) as add, mock.patch(
            "routes.systematic_review.pg_systematic.members",
            return_value=[{"user_id": "bob"}],
        ):
            missing = self.client.post(
                "/api/review-projects/p1/members", json={}
            )
            self.assertEqual(missing.status_code, 400)
            ok = self.client.post(
                "/api/review-projects/p1/members", json={"member": "bob"}
            )
        self.assertEqual(ok.status_code, 200)
        add.assert_called_once_with("p1", "bob", "reviewer")

    def test_import_records_limits_and_imports(self) -> None:
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ):
            not_list = self.client.post(
                "/api/review-projects/p1/import-records",
                json={"records": "not-list"},
            )
            self.assertEqual(not_list.status_code, 413)
            with mock.patch(
                "routes.systematic_review.pg_systematic.import_records",
                return_value={"matched": 1, "unmatched": 0},
            ) as imp:
                ok = self.client.post(
                    "/api/review-projects/p1/import-records",
                    json={"records": [{"title": "T"}]},
                )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["matched"], 1)
        imp.assert_called_once()

    def test_webhook_create_requires_http_url_and_delete(self) -> None:
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.notifications.add_webhook", return_value=7
        ) as add:
            bad = self.client.post(
                "/api/review-projects/p1/webhooks",
                json={"url": "ftp://x"},
            )
            self.assertEqual(bad.status_code, 400)
            created = self.client.post(
                "/api/review-projects/p1/webhooks",
                json={"url": "https://x.test/hook"},
            )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.get_json()["id"], 7)
        add.assert_called_once()
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ), mock.patch(
            "routes.systematic_review.notifications.delete_webhook"
        ) as delete:
            deleted = self.client.delete(
                "/api/review-projects/p1/webhooks/7"
            )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.get_json()["deleted"], 7)
        delete.assert_called_once_with(None, "p1", 7)

    def test_import_file_requires_file_and_parses(self) -> None:
        with mock.patch(
            "routes.systematic_review.pg_systematic.can_access", return_value=True
        ):
            missing = self.client.post(
                "/api/review-projects/p1/import-file",
                data={},
                content_type="multipart/form-data",
            )
            self.assertEqual(missing.status_code, 400)
            with mock.patch(
                "routes.systematic_review.importers.parse_file",
                return_value=[{"title": "T"}],
            ) as parse, mock.patch(
                "routes.systematic_review.pg_systematic.import_records",
                return_value={"matched": 1, "unmatched": 0},
            ):
                ok = self.client.post(
                    "/api/review-projects/p1/import-file",
                    data={
                        "file": (
                            io.BytesIO(b"@article{x}"),
                            "refs.bib",
                        )
                    },
                    content_type="multipart/form-data",
                )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["parsed"], 1)
        parse.assert_called_once()


if __name__ == "__main__":
    unittest.main()
