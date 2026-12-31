"""Papers actions write capability route tests."""

from __future__ import annotations

import io
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask

from build_db.parse_service import ParseStoreError
from routes.papers_actions import build_papers_actions_blueprint
from services.papers.annotations import (
    AnnotationConflict,
    AnnotationError,
    AnnotationNotFound,
)
from services.papers.enrich import EnrichError
from services.papers.review import ReviewError


class _FakeTaskManager:
    def __init__(self) -> None:
        self.created: list = []
        self.completed: list = []
        self.failed: list = []

    def create_task(self, kind, params=None):
        self.created.append((kind, params))
        return "t1"

    def is_cancelled(self, task_id):
        return False

    def cancel_task(self, task_id):
        return True

    def update_progress(self, task_id, message):
        pass

    def complete_task(self, task_id, result):
        self.completed.append((task_id, result))

    def fail_task(self, task_id, reason):
        self.failed.append((task_id, reason))


class _FakePaperStore:
    def __init__(self) -> None:
        self.uploader = ""
        self.workspace_ok = True
        self.deleted: list = []

    def exists(self, paper_id: str) -> bool:
        return paper_id == "p1"

    def filename(self, paper_id: str):
        if paper_id != "p1":
            return None
        return {"filename": "a.pdf", "uploaded_by": self.uploader, "license": ""}

    def in_workspace(self, paper_id: str, workspace_id: str) -> bool:
        return self.workspace_ok and paper_id == "p1"

    def assign_workspace(self, paper_id: str, workspace_id: str) -> None:
        pass

    def supplementary_counts(self) -> dict:
        return {}

    def delete(self, paper_id: str, actor_id: str = "", workspace_id: str = ""):
        if paper_id != "p1":
            return None
        self.deleted.append((paper_id, actor_id, workspace_id))
        return {"filename": "a.pdf"}


class PapersActionsWriteRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.env_patch = mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "0"})
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.docs = self.root / "documents"
        self.docs.mkdir()
        (self.docs / "a.pdf").write_bytes(b"%PDF-1.4")
        self.xml_dir = self.root / "documents_xml"
        self.xml_dir.mkdir()
        (self.xml_dir / "a.xml").write_text("<article/>", encoding="utf-8")
        (self.root / "build_db").mkdir()
        self.db = self.root / "research.db"
        self.store = _FakePaperStore()
        self.task_manager = _FakeTaskManager()
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(
            build_papers_actions_blueprint(
                db_path=self.db,
                project_root=self.root,
                get_task_manager=lambda: self.task_manager,
                log=app.logger,
                lookup=self._lookup,
                paper_store=self.store,
            )
        )
        self.client = app.test_client()

    @staticmethod
    def _lookup(filename: str):
        if filename != "a.pdf":
            return None
        return {
            "paper_id": "p1",
            "filename": "a.pdf",
            "title": "Paper A",
            "authors": "X",
            "year": 2026,
            "total_paragraphs": 10,
        }

    def test_delete_paper_owner_and_files(self) -> None:
        response = self.client.delete("/api/papers/p1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["deleted"], "p1")
        self.assertEqual(len(response.get_json()["files_removed"]), 2)
        self.assertFalse((self.docs / "a.pdf").exists())
        self.assertFalse((self.xml_dir / "a.xml").exists())
        self.assertEqual(self.store.deleted[0][0], "p1")
        self.store.uploader = "other"
        self.assertEqual(self.client.delete("/api/papers/p1").status_code, 403)
        self.store.uploader = ""
        self.assertEqual(self.client.delete("/api/papers/nope").status_code, 404)

    def test_annotate_pdf_add_delete_and_errors(self) -> None:
        class FakeAnnotator:
            ok = True

            def __init__(self, *args, **kwargs):
                pass

            def add_annotation(self, *args, **kwargs):
                return {"success": FakeAnnotator.ok, "action": "add"}

            def delete_annotation(self, *args, **kwargs):
                return {"success": FakeAnnotator.ok, "action": "delete"}

        missing = self.client.post(
            "/api/papers/p1/annotate", json={"page": 1, "type": "highlight"}
        )
        self.assertEqual(missing.status_code, 400)
        with mock.patch("services.pdf.annotator.PdfAnnotator", FakeAnnotator):
            added = self.client.post(
                "/api/papers/p1/annotate",
                json={"page": 1, "type": "highlight", "rect": [0, 0, 1, 1]},
            )
            deleted = self.client.post(
                "/api/papers/p1/annotate",
                json={
                    "action": "delete",
                    "page": 1,
                    "type": "highlight",
                    "rect": [0, 0, 1, 1],
                },
            )
            FakeAnnotator.ok = False
            failed = self.client.post(
                "/api/papers/p1/annotate",
                json={"page": 1, "type": "highlight", "rect": [0, 0, 1, 1]},
            )
        self.assertEqual(added.status_code, 200)
        self.assertEqual(added.get_json()["action"], "add")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.get_json()["action"], "delete")
        self.assertEqual(failed.status_code, 500)

    def test_paper_annotation_crud_and_error_mapping(self) -> None:
        with mock.patch(
            "routes.papers_actions_review.paper_annotations.create_annotation",
            return_value={"annotation_id": "a1"},
        ) as create:
            response = self.client.post(
                "/api/papers/p1/annotations",
                json={"para_id": "pa1", "kind": "note", "comment": "hi"},
            )
        self.assertEqual(response.status_code, 201)
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["paper_id"], "p1")
        self.assertEqual(kwargs["kind"], "note")
        self.assertEqual(kwargs["created_by"], "authenticated")
        for exc, status in (
            (AnnotationNotFound("missing"), 404),
            (AnnotationConflict("conflict"), 409),
            (AnnotationError("bad"), 400),
        ):
            with mock.patch(
                "routes.papers_actions_review.paper_annotations.create_annotation",
                side_effect=exc,
            ):
                response = self.client.post(
                    "/api/papers/p1/annotations", json={"para_id": "pa1"}
                )
            self.assertEqual(response.status_code, status)
        with mock.patch(
            "routes.papers_actions_review.paper_annotations.update_annotation",
            return_value={"annotation_id": "a1"},
        ) as update:
            response = self.client.patch(
                "/api/papers/p1/annotations/a1", json={"comment": "new"}
            )
        self.assertEqual(response.status_code, 200)
        update.assert_called_once_with(
            "a1",
            paper_id="p1",
            kind=None,
            color=None,
            comment="new",
            tags=None,
        )
        for exc, status in (
            (AnnotationNotFound("missing"), 404),
            (AnnotationConflict("conflict"), 409),
            (AnnotationError("bad"), 400),
        ):
            with mock.patch(
                "routes.papers_actions_review.paper_annotations.update_annotation",
                side_effect=exc,
            ):
                response = self.client.patch(
                    "/api/papers/p1/annotations/a1", json={"comment": "x"}
                )
            self.assertEqual(response.status_code, status)
        with mock.patch(
            "routes.papers_actions_review.paper_annotations.delete_annotation",
            return_value={"deleted": "a1"},
        ) as delete:
            response = self.client.delete("/api/papers/p1/annotations/a1")
        self.assertEqual(response.status_code, 200)
        delete.assert_called_once_with("a1", paper_id="p1")
        with mock.patch(
            "routes.papers_actions_review.paper_annotations.delete_annotation",
            side_effect=AnnotationNotFound("missing"),
        ):
            response = self.client.delete("/api/papers/p1/annotations/a1")
        self.assertEqual(response.status_code, 404)

    def test_code_link_extract_and_manual_add(self) -> None:
        with mock.patch(
            "routes.papers_actions_reader.extract_and_store",
            return_value={"links": [{"link_id": "l1"}]},
        ) as extract:
            response = self.client.post("/api/papers/p1/code-links/extract")
        self.assertEqual(response.status_code, 200)
        extract.assert_called_once_with("p1")
        with mock.patch(
            "routes.papers_actions_reader.manual_link",
            return_value={"link_id": "l1"},
        ) as manual:
            response = self.client.post(
                "/api/papers/p1/code-links",
                json={
                    "url": "https://github.com/x/y",
                    "license": "MIT",
                    "commit": "abc",
                    "status": "validated",
                },
            )
        self.assertEqual(response.status_code, 201)
        manual.assert_called_once_with(
            "p1",
            "https://github.com/x/y",
            license_value="MIT",
            commit_sha="abc",
            status="validated",
        )
        self.assertEqual(
            self.client.post("/api/papers/p1/code-links", json={}).status_code, 400
        )
        with mock.patch(
            "routes.papers_actions_reader.manual_link",
            side_effect=ValueError("bad url"),
        ):
            response = self.client.post(
                "/api/papers/p1/code-links", json={"url": "not-a-url"}
            )
        self.assertEqual(response.status_code, 400)

    def test_code_link_validate_and_bind_mapping(self) -> None:
        with mock.patch(
            "routes.papers_actions_reader.validate_link",
            return_value={"status": "validated"},
        ) as validate:
            response = self.client.post("/api/papers/p1/code-links/l1/validate")
        self.assertEqual(response.status_code, 200)
        validate.assert_called_once_with("p1", "l1")
        with mock.patch(
            "routes.papers_actions_reader.validate_link",
            return_value={"status": "failed"},
        ):
            response = self.client.post("/api/papers/p1/code-links/l1/validate")
        self.assertEqual(response.status_code, 422)
        with mock.patch(
            "routes.papers_actions_reader.validate_link", side_effect=KeyError("l1")
        ):
            response = self.client.post("/api/papers/p1/code-links/l1/validate")
        self.assertEqual(response.status_code, 404)
        with mock.patch(
            "routes.papers_actions_reader.bind_link",
            return_value={"binding_id": "b1"},
        ) as bind:
            response = self.client.post(
                "/api/papers/p1/code-links/l1/bind",
                json={
                    "library_id": "lib1",
                    "snapshot_id": "s1",
                    "parser_supported": True,
                    "reason": "ok",
                },
            )
        self.assertEqual(response.status_code, 201)
        bind.assert_called_once_with(
            "p1",
            "l1",
            library_id="lib1",
            snapshot_id="s1",
            parser_supported=True,
            reason="ok",
        )
        self.assertEqual(
            self.client.post("/api/papers/p1/code-links/l1/bind", json={}).status_code,
            400,
        )
        for exc, status in (
            (KeyError("l1"), 404),
            (ValueError("bad"), 400),
            (LookupError("conflict"), 409),
            (RuntimeError("unavailable"), 503),
        ):
            with mock.patch(
                "routes.papers_actions_reader.bind_link", side_effect=exc
            ):
                response = self.client.post(
                    "/api/papers/p1/code-links/l1/bind",
                    json={"library_id": "lib1"},
                )
            self.assertEqual(response.status_code, status)

    def test_enrich_success_and_error_mapping(self) -> None:
        with mock.patch(
            "routes.papers_actions_review.paper_enrich.enrich_paper",
            return_value={"ok": True, "external_ids": {}},
        ) as enrich:
            response = self.client.post("/api/papers/p1/enrich")
        self.assertEqual(response.status_code, 200)
        enrich.assert_called_once_with("p1")
        for exc, status in (
            (EnrichError("paper not found"), 404),
            (EnrichError("bad input"), 400),
            (RuntimeError("boom"), 502),
        ):
            with mock.patch(
                "routes.papers_actions_review.paper_enrich.enrich_paper",
                side_effect=exc,
            ):
                response = self.client.post("/api/papers/p1/enrich")
            self.assertEqual(response.status_code, status)

    def test_evidence_requires_query_and_delegates(self) -> None:
        with mock.patch(
            "routes.papers_actions_reader.paper_evidence",
            return_value=[{"sentence_id": "s1"}],
        ) as evidence:
            response = self.client.post(
                "/api/papers/p1/evidence", json={"query": "sepsis", "top_k": 5}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["evidence"][0]["sentence_id"], "s1")
        evidence.assert_called_once_with("p1", "sepsis", top_k=5)
        self.assertEqual(
            self.client.post("/api/papers/p1/evidence", json={}).status_code, 400
        )
        self.assertEqual(
            self.client.post(
                "/api/papers/p1/evidence", json={"query": "q", "top_k": "x"}
            ).status_code,
            400,
        )

    def test_review_and_publish_mapping(self) -> None:
        with mock.patch(
            "routes.papers_actions_review.paper_review.set_decision",
            return_value={"decision": "accepted"},
        ) as decide:
            response = self.client.post(
                "/api/papers/p1/review",
                json={"decision": "accepted", "notes": "ok", "force": True},
            )
        self.assertEqual(response.status_code, 200)
        decide.assert_called_once_with(
            "p1",
            "accepted",
            reviewer="authenticated",
            notes="ok",
            force=True,
        )
        with mock.patch(
            "routes.papers_actions_review.paper_review.set_decision",
            side_effect=ReviewError("cannot accept"),
        ):
            response = self.client.post(
                "/api/papers/p1/review", json={"decision": "accepted"}
            )
        self.assertEqual(response.status_code, 409)
        with mock.patch(
            "routes.papers_actions_review.paper_review.publish",
            return_value={"doi": "10.1/x"},
        ) as publish:
            response = self.client.post("/api/papers/p1/publish")
        self.assertEqual(response.status_code, 200)
        publish.assert_called_once_with("p1")
        with mock.patch(
            "routes.papers_actions_review.paper_review.publish",
            side_effect=ReviewError("not approved"),
        ):
            response = self.client.post("/api/papers/p1/publish")
        self.assertEqual(response.status_code, 409)

    def test_replication_plan_requires_target_and_maps_status(self) -> None:
        self.assertEqual(
            self.client.post("/api/papers/p1/replication-plan", json={}).status_code,
            400,
        )
        with mock.patch(
            "routes.papers_actions_reader.replication_plan",
            return_value={"status": "ready", "plan": []},
        ) as plan:
            response = self.client.post(
                "/api/papers/p1/replication-plan", json={"target": "data.csv"}
            )
        self.assertEqual(response.status_code, 200)
        plan.assert_called_once_with("p1", "data.csv")
        with mock.patch(
            "routes.papers_actions_reader.replication_plan",
            return_value={"status": "blocked", "plan": []},
        ):
            response = self.client.post(
                "/api/papers/p1/replication-plan", json={"target": "data.csv"}
            )
        self.assertEqual(response.status_code, 409)
        with mock.patch(
            "routes.papers_actions_reader.replication_plan",
            side_effect=ValueError("bad target"),
        ):
            response = self.client.post(
                "/api/papers/p1/replication-plan", json={"target": "data.csv"}
            )
        self.assertEqual(response.status_code, 400)

    def test_supplementary_upload_delete_and_link(self) -> None:
        class FakeWriter:
            insert_ok = True
            delete_ok = True
            files: list = []
            inserted: list = []

            def __init__(self):
                pass

            def insert_supplementary_file(self, row):
                FakeWriter.inserted.append(row)
                return FakeWriter.insert_ok

            def get_supplementary_files(self, paper_id):
                return list(FakeWriter.files)

            def delete_supplementary_file(self, supp_id):
                FakeWriter.deleted_id = supp_id
                return FakeWriter.delete_ok

        with mock.patch("build_db.db_writer.DatabaseWriter", FakeWriter):
            self.assertEqual(
                self.client.post(
                    "/api/papers/p1/supplementary",
                    data={},
                    content_type="multipart/form-data",
                ).status_code,
                400,
            )
            uploaded = self.client.post(
                "/api/papers/p1/supplementary",
                data={
                    "file": (io.BytesIO(b"hello"), "notes.txt"),
                    "description": "desc",
                },
                content_type="multipart/form-data",
            )
            self.assertEqual(uploaded.status_code, 200)
            self.assertTrue(uploaded.get_json()["success"])
            self.assertEqual(uploaded.get_json()["filename"], "notes.txt")
            self.assertTrue((self.docs / "notes.txt").exists())
            self.assertEqual(FakeWriter.inserted[-1]["paper_id"], "p1")
            FakeWriter.insert_ok = False
            failed = self.client.post(
                "/api/papers/p1/supplementary",
                data={"file": (io.BytesIO(b"bad"), "bad.txt")},
                content_type="multipart/form-data",
            )
            self.assertEqual(failed.status_code, 500)
            self.assertFalse((self.docs / "bad.txt").exists())
            FakeWriter.insert_ok = True
            FakeWriter.files = [
                {"supp_id": "s1", "filename": "notes.txt", "file_path": "notes.txt"}
            ]
            deleted = self.client.delete(
                "/api/papers/p1/supplementary/s1?delete_file=1"
            )
            self.assertEqual(deleted.status_code, 200)
            self.assertEqual(deleted.get_json()["supp_id"], "s1")
            self.assertFalse((self.docs / "notes.txt").exists())
            self.assertEqual(
                self.client.delete("/api/papers/p1/supplementary/nope").status_code,
                404,
            )
            FakeWriter.files = [
                {"supp_id": "s2", "filename": "missing.txt", "file_path": "missing.txt"}
            ]
            FakeWriter.delete_ok = False
            failed_delete = self.client.delete("/api/papers/p1/supplementary/s2")
            self.assertEqual(failed_delete.status_code, 500)
            FakeWriter.delete_ok = True
            (self.docs / "linked.csv").write_bytes(b"a,b")
            linked = self.client.post(
                "/api/papers/p1/supplementary/link",
                json={"filename": "linked.csv", "description": "linked"},
            )
            self.assertEqual(linked.status_code, 200)
            self.assertEqual(linked.get_json()["filename"], "linked.csv")
            self.assertEqual(
                self.client.post(
                    "/api/papers/p1/supplementary/link", json={}
                ).status_code,
                400,
            )
            self.assertEqual(
                self.client.post(
                    "/api/papers/p1/supplementary/link",
                    json={"filename": "missing.csv"},
                ).status_code,
                404,
            )

    def test_import_saves_paper_and_supplementary_files(self) -> None:
        self.assertEqual(self.client.post("/api/papers/import", data={}).status_code, 400)
        only_paper = self.client.post(
            "/api/papers/import",
            data={"paper": (io.BytesIO(b"%PDF-1.4"), "import.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(only_paper.status_code, 200)
        body = only_paper.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["paper_filename"], "import.pdf")
        self.assertEqual(body["supplementary_count"], 0)
        self.assertTrue((self.docs / "import.pdf").exists())
        with_supp = self.client.post(
            "/api/papers/import",
            data={
                "paper": (io.BytesIO(b"%PDF-1.4"), "import2.pdf"),
                "supplementary": [
                    (io.BytesIO(b"one"), "s1.txt"),
                    (io.BytesIO(b"two"), "s2.txt"),
                ],
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(with_supp.status_code, 200)
        body = with_supp.get_json()
        self.assertEqual(body["supplementary_count"], 2)
        names = {item["filename"] for item in body["supplementary_files"]}
        self.assertEqual(names, {"s1.txt", "s2.txt"})
        self.assertTrue((self.docs / "s1.txt").exists())
        self.assertTrue((self.docs / "s2.txt").exists())

    def test_parse_validates_and_returns_already_parsed(self) -> None:
        self.assertEqual(self.client.post("/api/papers/parse", json={}).status_code, 400)
        self.assertEqual(
            self.client.post(
                "/api/papers/parse", json={"filename": "../x.pdf"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/papers/parse", json={"filename": "notes.txt"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/papers/parse", json={"filename": "missing.pdf"}
            ).status_code,
            404,
        )
        response = self.client.post(
            "/api/papers/parse", json={"filename": "a.pdf"}
        )
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["status"], "already_parsed")
        self.assertEqual(body["paper_id"], "p1")
        self.assertEqual(body["paragraph_count"], 10)
        (self.docs / "b.pdf").write_bytes(b"%PDF-1.4")
        with mock.patch(
            "routes.papers_actions_parse.parse_and_store",
            return_value={
                "paper_id": "p2",
                "title": "Paper B",
                "paragraph_count": 3,
                "stats": {"tables": 0},
            },
        ) as parse:
            response = self.client.post(
                "/api/papers/parse", json={"filename": "b.pdf"}
            )
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["status"], "parsed")
        self.assertEqual(body["paper_id"], "p2")
        self.assertEqual(body["stats"], {"tables": 0})
        self.assertEqual(
            parse.call_args.args[1], self.docs / "b.pdf"
        )
        self.assertEqual(parse.call_args.args[2], "b.pdf")
        self.assertEqual(parse.call_args.kwargs["grobid_mode"], "auto")
        with mock.patch(
            "routes.papers_actions_parse.parse_and_store",
            side_effect=ParseStoreError("db failed"),
        ):
            response = self.client.post(
                "/api/papers/parse", json={"filename": "b.pdf"}
            )
        self.assertEqual(response.status_code, 500)

    def test_parse_async_validates_and_returns_task(self) -> None:
        self.assertEqual(
            self.client.post("/api/papers/parse_async", json={}).status_code, 400
        )
        self.assertEqual(
            self.client.post(
                "/api/papers/parse_async", json={"filename": "../x.pdf"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/papers/parse_async", json={"filename": "missing.pdf"}
            ).status_code,
            404,
        )
        with mock.patch(
            "routes.papers_actions_parse.parse_running_count", return_value=3
        ):
            busy = self.client.post(
                "/api/papers/parse_async", json={"filename": "a.pdf"}
            )
        self.assertEqual(busy.status_code, 429)
        self.assertEqual(busy.get_json()["limit"], 3)
        self.assertEqual(self.task_manager.created, [])
        with mock.patch(
            "routes.papers_actions_parse.parse_running_count", return_value=0
        ):
            response = self.client.post(
                "/api/papers/parse_async", json={"filename": "a.pdf"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"task_id": "t1"})
        self.assertEqual(
            self.task_manager.created, [("parse_paper", {"filename": "a.pdf"})]
        )
        deadline = time.time() + 2
        while time.time() < deadline and not self.task_manager.completed:
            time.sleep(0.01)
        self.assertTrue(self.task_manager.completed)
        self.assertEqual(
            self.task_manager.completed[0][1]["status"], "already_parsed"
        )
        (self.docs / "b.pdf").write_bytes(b"%PDF-1.4")
        with mock.patch(
            "routes.papers_actions_parse.parse_running_count", return_value=0
        ), mock.patch(
            "routes.papers_actions_parse.parse_and_store",
            return_value={
                "paper_id": "p2",
                "title": "Paper B",
                "paragraph_count": 3,
                "stats": {},
            },
        ) as parse:
            response = self.client.post(
                "/api/papers/parse_async", json={"filename": "b.pdf"}
            )
            deadline = time.time() + 2
            while time.time() < deadline and len(self.task_manager.completed) < 2:
                time.sleep(0.01)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.task_manager.completed[1][1]["status"], "parsed")
        parse.assert_called_once()

    def test_paper_routes_require_workspace_and_paper_scope(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_AUTH_REQUIRED": "1"}):
            response = self.client.post(
                "/api/papers/p1/evidence", json={"query": "q"}
            )
        self.assertEqual(response.status_code, 401)
        self.store.workspace_ok = False
        response = self.client.post("/api/papers/p1/evidence", json={"query": "q"})
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
