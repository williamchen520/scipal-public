"""P0-03 regression tests: import path boundary and workspace binding.

Audit baseline V-02: POST /api/imports trusted client staged_path/fallback_path,
the import session was bound to the global tenant env, and content_hash was not
validated.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask

from routes.imports import build_imports_blueprint
from services.imports import orchestrator, session
from services.imports.code_lane import AdapterUnavailable as CodeAdapterUnavailable
from services.imports.code_lane import CodeLaneAdapter
from services.imports.paper_lane import AdapterUnavailable, PaperLaneAdapter
from services.security.principal import Principal


class _FakeResult:
    def fetchone(self):
        return None

    def fetchall(self):
        return []


class _FakePG:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        return _FakeResult()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ImportBoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        patcher = mock.patch(
            "services.imports.session.tenant_staging_root",
            return_value=self.root,
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.env = mock.patch.dict(
            os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}, clear=False
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def _create(self, items, **kwargs):
        pg = _FakePG()
        with mock.patch.object(session, "core_connection", return_value=pg), \
             mock.patch.object(
                 session, "get_import", return_value={"import_id": "imp_t", "items": []}
             ):
            session.create_import(
                tenant_id="default",
                library_id="lib",
                origin="manual",
                items=items,
                **kwargs,
            )
        return pg

    def test_absolute_client_path_rejected(self) -> None:
        outside = self.root.parent / "outside.xml"
        with self.assertRaises(session.ImportSessionError):
            self._create([{"staged_path": str(outside)}])

    def test_parent_traversal_rejected(self) -> None:
        with self.assertRaises(session.ImportSessionError):
            self._create([{"staged_path": "../outside.xml"}])

    def test_relative_path_resolved_and_hash_computed(self) -> None:
        target = self.root / "sub" / "paper.xml"
        target.parent.mkdir(parents=True)
        target.write_text("<article/>", encoding="utf-8")
        pg = self._create([{"staged_path": "sub/paper.xml"}])
        inserts = [params for sql, params in pg.calls if "INSERT INTO import_items" in sql]
        self.assertEqual(len(inserts), 1)
        stored = inserts[0]
        self.assertIn(str(target.resolve()), stored)
        self.assertIn(hashlib.sha256(target.read_bytes()).hexdigest(), stored)

    def test_content_hash_mismatch_rejected(self) -> None:
        target = self.root / "paper.xml"
        target.write_text("<article/>", encoding="utf-8")
        with self.assertRaises(session.ImportSessionError):
            self._create([
                {"staged_path": "paper.xml", "content_hash": "0" * 64}
            ])

    def test_symlink_escape_rejected(self) -> None:
        outside = self.root.parent / "secret.xml"
        outside.write_text("<article/>", encoding="utf-8")
        link = self.root / "link.xml"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation is not permitted on this host")
        with self.assertRaises(session.ImportSessionError):
            self._create([{"staged_path": "link.xml"}])

    def test_process_stage_revalidates_boundary(self) -> None:
        outside = self.root.parent / "secret.xml"
        outside.write_text("<article/>", encoding="utf-8")
        payload = {
            "import_id": "imp_1",
            "tenant_id": "default",
            "items": [
                {
                    "item_id": "i1",
                    "source_kind": "jats",
                    "status": "detected",
                    "staged_path": str(outside),
                }
            ],
        }

        class _Adapter:
            called = False

            def process(self, item):
                _Adapter.called = True
                return "parsed"

        with mock.patch.object(
            orchestrator.session, "get_import", return_value=payload
        ), mock.patch.object(
            orchestrator.session, "validate_item_paths", wraps=session.validate_item_paths
        ) as validate, mock.patch.object(
            orchestrator.session, "set_item_status"
        ) as set_status, mock.patch.object(
            orchestrator.session, "finalize_session"
        ):
            orchestrator.process_import("imp_1", paper_adapter=_Adapter())
        self.assertTrue(validate.called)
        self.assertFalse(_Adapter.called)
        self.assertEqual(set_status.call_args.args[2], "failed")

    def test_lanes_require_staged_path_not_source_uri(self) -> None:
        target = self.root / "paper.xml"
        target.write_text("<article/>", encoding="utf-8")
        item = {
            "import_id": "imp_1",
            "item_id": "i1",
            "created_by": "test",
            "source_kind": "jats",
            "staged_path": "",
            "source_uri": str(target),
        }
        with self.assertRaises(AdapterUnavailable):
            PaperLaneAdapter(build=False).process(item)
        code = self.root / "a.py"
        code.write_text("def f():\n    return 1\n", encoding="utf-8")
        with self.assertRaises(CodeAdapterUnavailable):
            CodeLaneAdapter(build=False).process(
                {
                    "import_id": "imp_1",
                    "item_id": "i1",
                    "created_by": "test",
                    "source_kind": "python",
                    "staged_path": "",
                    "source_uri": str(code),
                }
            )

    def test_code_directory_file_limit(self) -> None:
        directory = self.root / "repo"
        directory.mkdir()
        for index in range(201):
            (directory / f"f{index}.py").write_text("x = 1\n", encoding="utf-8")
        with mock.patch(
            "services.imports.code_lane.session.set_item_parsed"
        ):
            with self.assertRaises(CodeAdapterUnavailable):
                CodeLaneAdapter(build=False).process(
                    {
                        "import_id": "imp_1",
                        "item_id": "i1",
                        "created_by": "test",
                        "source_kind": "python",
                        "staged_path": str(directory),
                    }
                )


class ImportWorkspaceBindingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_imports_blueprint())
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"
        patcher = mock.patch.dict(
            os.environ, {"SCIPAL_AUTH_REQUIRED": "0"}, clear=False
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def _principal(self, workspace: str):
        return Principal(
            user_id="u1", workspace_id=workspace, roles=("owner",), kind="user"
        )

    def test_create_import_binds_principal_workspace(self) -> None:
        principal = self._principal("ws_a")
        with mock.patch("routes.imports.current", return_value=principal), \
             mock.patch(
                 "routes.imports.import_session.create_import",
                 return_value={"import_id": "imp_1", "items": []},
             ) as create:
            response = self.client.post(
                "/api/imports",
                json={"library_id": "lib", "items": [{"uri": "a.pdf"}]},
            )
        self.assertEqual(response.status_code, 201)
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["tenant_id"], "ws_a")
        self.assertEqual(kwargs["created_by"], "u1")

    def test_cross_workspace_import_hidden(self) -> None:
        principal = self._principal("ws_a")
        with mock.patch("routes.imports.current", return_value=principal), \
             mock.patch(
                 "routes.imports.import_session.get_import",
                 return_value={"import_id": "imp_1", "tenant_id": "ws_b"},
             ):
            response = self.client.get("/api/imports/imp_1")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
