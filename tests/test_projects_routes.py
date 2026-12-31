"""Project API workspace isolation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flask import Flask

from routes.projects import build_projects_blueprint
from services.tenancy import add_member, create_user, create_workspace
from tests.support.projects_memory import MemoryProjects


class ProjectRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "projects.db"
        self.alice = create_user("alice", "long-enough-password", db_path=self.db)
        self.bob = create_user("bob", "long-enough-password", db_path=self.db)
        self.ws_a = create_workspace("A", self.alice["user_id"], db_path=self.db)["workspace_id"]
        self.ws_b = create_workspace("B", self.bob["user_id"], db_path=self.db)["workspace_id"]
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(build_projects_blueprint(db_path=self.db, backend=MemoryProjects(self.db)))
        self.client = app.test_client()

    def login(self, user: dict, workspace_id: str) -> None:
        with self.client.session_transaction() as session:
            session["user_id"] = user["user_id"]
            session["workspace_id"] = workspace_id

    def test_create_and_get(self) -> None:
        self.login(self.alice, self.ws_a)
        created = self.client.post("/api/projects", json={"name": "Project A"})
        self.assertEqual(created.status_code, 201)
        project_id = created.get_json()["project_id"]
        detail = self.client.get(f"/api/projects/{project_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.get_json()["name"], "Project A")

    def test_other_workspace_cannot_read(self) -> None:
        self.login(self.alice, self.ws_a)
        project_id = self.client.post("/api/projects", json={"name": "A"}).get_json()["project_id"]
        self.login(self.bob, self.ws_b)
        self.assertEqual(self.client.get(f"/api/projects/{project_id}").status_code, 404)
        self.assertEqual(self.client.get("/api/projects").get_json()["projects"], [])

    def test_project_audit_filters_workspace_and_denies_outsider(self) -> None:
        class AuditPg:
            def __init__(self) -> None:
                self.sql = ""
                self.params = None

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, sql, params=None):
                self.sql = sql
                self.params = params
                return self

            def fetchall(self):
                return [
                    {
                        "id": 1,
                        "actor_user_id": "alice",
                        "action": "create",
                        "target": self.params[1] if self.params else "",
                        "detail": "",
                        "created_at": "now",
                    }
                ]

        self.login(self.alice, self.ws_a)
        project_id = self.client.post(
            "/api/projects", json={"name": "A"}
        ).get_json()["project_id"]
        pg = AuditPg()
        with mock.patch("routes.projects.core_connection", return_value=pg):
            response = self.client.get(f"/api/projects/{project_id}/audit")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(pg.params, (self.ws_a, project_id))
        self.assertIn("workspace_id=%s AND target=%s", pg.sql)
        self.assertEqual(response.get_json()["events"][0]["action"], "create")
        self.login(self.bob, self.ws_b)
        self.assertEqual(
            self.client.get(f"/api/projects/{project_id}/audit").status_code, 404
        )

    def test_project_audit_requires_login(self) -> None:
        self.login(self.alice, self.ws_a)
        project_id = self.client.post(
            "/api/projects", json={"name": "A"}
        ).get_json()["project_id"]
        with self.client.session_transaction() as session:
            session.clear()
        self.assertEqual(
            self.client.get(f"/api/projects/{project_id}/audit").status_code, 401
        )

    def test_member_sees_joined_project(self) -> None:
        self.login(self.alice, self.ws_a)
        project_id = self.client.post("/api/projects", json={"name": "A"}).get_json()["project_id"]
        add_member(self.ws_a, self.bob["user_id"], "member", db_path=self.db)
        self.client.post(
            f"/api/projects/{project_id}/members",
            json={"user_id": self.bob["user_id"], "role": "member"},
        )
        self.login(self.bob, self.ws_a)
        self.assertEqual(len(self.client.get("/api/projects").get_json()["projects"]), 1)

    def test_non_owner_cannot_update(self) -> None:
        self.login(self.alice, self.ws_a)
        project_id = self.client.post("/api/projects", json={"name": "A"}).get_json()["project_id"]
        add_member(self.ws_a, self.bob["user_id"], "member", db_path=self.db)
        self.login(self.bob, self.ws_a)
        self.assertEqual(
            self.client.put(f"/api/projects/{project_id}", json={"name": "Hacked"}).status_code,
            404,
        )

    def test_owner_can_update_project(self) -> None:
        self.login(self.alice, self.ws_a)
        project_id = self.client.post(
            "/api/projects", json={"name": "A"}
        ).get_json()["project_id"]
        updated = self.client.put(
            f"/api/projects/{project_id}",
            json={"name": "B", "description": "d", "status": "paused"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["name"], "B")
        self.assertEqual(updated.get_json()["status"], "paused")

    def test_owner_can_copy_project_and_member_cannot(self) -> None:
        self.login(self.alice, self.ws_a)
        project_id = self.client.post(
            "/api/projects", json={"name": "A"}
        ).get_json()["project_id"]
        copied = self.client.post(f"/api/projects/{project_id}/copy")
        self.assertEqual(copied.status_code, 201)
        body = copied.get_json()
        self.assertNotEqual(body["project_id"], project_id)
        self.assertEqual(body["copied_from"], project_id)
        self.assertEqual(body["name"], "Copy of A")
        add_member(self.ws_a, self.bob["user_id"], "member", db_path=self.db)
        self.login(self.bob, self.ws_a)
        self.assertEqual(
            self.client.post(f"/api/projects/{project_id}/copy").status_code, 404
        )

    def test_owner_can_remove_member_and_last_owner_is_protected(self) -> None:
        self.login(self.alice, self.ws_a)
        project_id = self.client.post(
            "/api/projects", json={"name": "A"}
        ).get_json()["project_id"]
        add_member(self.ws_a, self.bob["user_id"], "member", db_path=self.db)
        self.assertEqual(
            self.client.post(
                f"/api/projects/{project_id}/members",
                json={"user_id": self.bob["user_id"], "role": "member"},
            ).status_code,
            201,
        )
        removed = self.client.delete(
            f"/api/projects/{project_id}/members/{self.bob['user_id']}"
        )
        self.assertEqual(removed.status_code, 200)
        self.login(self.bob, self.ws_a)
        self.assertEqual(
            self.client.get(f"/api/projects/{project_id}").status_code, 404
        )
        self.login(self.alice, self.ws_a)
        self.assertEqual(
            self.client.delete(
                f"/api/projects/{project_id}/members/{self.alice['user_id']}"
            ).status_code,
            400,
        )

    def test_project_writes_require_login(self) -> None:
        endpoints = [
            ("POST", "/api/projects"),
            ("PUT", "/api/projects/p1"),
            ("POST", "/api/projects/p1/copy"),
            ("POST", "/api/projects/p1/members"),
        ]
        for method, path in endpoints:
            with self.subTest(method=method, path=path):
                response = self.client.open(path, method=method, json={})
                self.assertEqual(response.status_code, 401)

    def test_project_link_create_and_delete_are_workspace_scoped(self) -> None:
        class LinkPg:
            def __init__(self) -> None:
                self.sql: list[str] = []
                self.params: list = []
                self.commits = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def execute(self, sql, params=None):
                self.sql.append(sql)
                self.params.append(params)
                return self

            def fetchone(self):
                return {"found": 1}

            def commit(self):
                self.commits += 1

        self.login(self.alice, self.ws_a)
        project_id = self.client.post(
            "/api/projects", json={"name": "A"}
        ).get_json()["project_id"]
        pg = LinkPg()
        with mock.patch("routes.projects.require_human_action"), mock.patch(
            "routes.projects.core_connection", return_value=pg
        ):
            created = self.client.post(
                f"/api/projects/{project_id}/links",
                json={"kind": "claim", "target_id": "cl_1"},
            )
        self.assertEqual(created.status_code, 201)
        self.assertTrue(any("INSERT INTO project_claims" in sql for sql in pg.sql))
        self.assertIn(
            (project_id, "cl_1", self.ws_a, self.alice["user_id"]), pg.params
        )
        with mock.patch("routes.projects.require_human_action"), mock.patch(
            "routes.projects.core_connection", return_value=pg
        ):
            deleted = self.client.delete(
                f"/api/projects/{project_id}/links/claim/cl_1"
            )
        self.assertEqual(deleted.status_code, 200)
        self.assertTrue(any("DELETE FROM project_claims" in sql for sql in pg.sql))
        self.assertIn((project_id, "cl_1", self.ws_a), pg.params)

    def test_project_link_rejects_invalid_kind(self) -> None:
        self.login(self.alice, self.ws_a)
        project_id = self.client.post(
            "/api/projects", json={"name": "A"}
        ).get_json()["project_id"]
        with mock.patch("routes.projects.require_human_action"):
            response = self.client.post(
                f"/api/projects/{project_id}/links",
                json={"kind": "bogus", "target_id": "x"},
            )
        self.assertEqual(response.status_code, 400)

    def test_project_quota_snapshot_is_opt_in(self) -> None:
        self.login(self.alice, self.ws_a)
        project_id = self.client.post("/api/projects", json={"name": "A"}).get_json()["project_id"]
        snapshot = {
            "available": True,
            "configured": True,
            "quota": {"priority": 0, "max_running": 2},
            "usage": {"queued": 1, "running": 2, "running_by_type": {"paper_analysis": 2}},
        }
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(
            build_projects_blueprint(
                db_path=self.db,
                backend=MemoryProjects(self.db),
                quota_reader=lambda _project_id: snapshot,
            )
        )
        client = app.test_client()
        self.login(self.alice, self.ws_a)
        with client.session_transaction() as session:
            session["user_id"] = self.alice["user_id"]
            session["workspace_id"] = self.ws_a
        plain = client.get(f"/api/projects/{project_id}")
        self.assertNotIn("quota", plain.get_json())
        detail = client.get(f"/api/projects/{project_id}?include_quota=1")
        self.assertEqual(detail.get_json()["quota"], snapshot)
        listing = client.get("/api/projects?include_quota=1")
        self.assertEqual(listing.get_json()["projects"][0]["quota"], snapshot)


if __name__ == "__main__":
    unittest.main()
