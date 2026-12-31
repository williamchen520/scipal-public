"""Tenancy API routes."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from flask import Flask

from routes.audit import build_audit_blueprint
from routes.tenancy import _LOGIN_FAILURES, build_tenancy_blueprint
from services.tenancy import create_user


class TenancyRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        _LOGIN_FAILURES.clear()
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "research.db"
        self.owner = create_user("owner", "long-enough-password", db_path=self.db)
        self.member = create_user("member", "long-enough-password", db_path=self.db)
        app = Flask(__name__)
        app.secret_key = "test-secret"
        app.register_blueprint(build_tenancy_blueprint(db_path=self.db))
        self.client = app.test_client()

    def login(self, username: str = "owner", password: str = "long-enough-password"):
        return self.client.post("/api/auth/login", json={"username": username, "password": password})

    def test_login_rejects_bad_password(self) -> None:
        response = self.login(password="wrong-password")
        self.assertEqual(response.status_code, 401)

    def test_login_rate_limited_after_five_failures(self) -> None:
        for _ in range(5):
            self.assertEqual(self.login(password="wrong-password").status_code, 401)
        self.assertEqual(self.login(password="wrong-password").status_code, 429)
        self.assertEqual(self.login().status_code, 429)

    def test_login_and_me(self) -> None:
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["user"]["username"], "owner")
        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.get_json()["user_id"], self.owner["user_id"])

    def test_unauthenticated_me(self) -> None:
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_create_workspace_and_list(self) -> None:
        self.login()
        created = self.client.post("/api/workspaces", json={"name": "Lab A"})
        self.assertEqual(created.status_code, 201)
        workspace_id = created.get_json()["workspace_id"]
        listed = self.client.get("/api/workspaces").get_json()["workspaces"]
        self.assertIn(workspace_id, {item["workspace_id"] for item in listed})

    def test_owner_can_add_member(self) -> None:
        self.login()
        workspace_id = self.client.post("/api/workspaces", json={"name": "Lab A"}).get_json()["workspace_id"]
        response = self.client.post(
            f"/api/workspaces/{workspace_id}/members",
            json={"username": "member", "role": "member"},
        )
        self.assertEqual(response.status_code, 201)
        members = self.client.get(f"/api/workspaces/{workspace_id}/members").get_json()["members"]
        self.assertEqual({item["username"] for item in members}, {"owner", "member"})

    def test_member_cannot_add_member(self) -> None:
        self.login("owner")
        workspace_id = self.client.post("/api/workspaces", json={"name": "Lab A"}).get_json()["workspace_id"]
        self.client.post(
            f"/api/workspaces/{workspace_id}/members",
            json={"username": "member", "role": "member"},
        )
        self.client.post("/api/auth/logout")
        self.login("member")
        response = self.client.post(
            f"/api/workspaces/{workspace_id}/members",
            json={"username": "owner", "role": "viewer"},
        )
        self.assertEqual(response.status_code, 403)

    def test_role_actions(self) -> None:
        self.login()
        workspace_id = self.client.post("/api/workspaces", json={"name": "Lab A"}).get_json()["workspace_id"]
        role = self.client.get(f"/api/workspaces/{workspace_id}/role").get_json()
        self.assertEqual(role["role"], "owner")
        self.assertIn("manage_members", role["actions"])

    def test_logout(self) -> None:
        self.login()
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)


class _AuditStore:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def audit_stats(self, workspace_id: str, **filters):
        self.calls.append(("stats", filters))
        return {"total": 0, "by_action": [], "by_actor": [], "by_day": []}

    def audit_page(self, workspace_id: str, **filters):
        self.calls.append(("page", filters))
        return [], False

    def audit_export(self, workspace_id: str, **filters):
        self.calls.append(("export", filters))
        return []


class AuditRoleScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = _AuditStore()
        self.app = Flask(__name__)
        self.app.secret_key = "test-secret"
        self.app.register_blueprint(
            build_audit_blueprint(db_path=Path("unused"), store=self.store)
        )
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = "u1"

    def _get(self, path: str, role: str | None):
        membership = SimpleNamespace(role=role) if role is not None else None
        with mock.patch("routes.audit.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.audit.get_membership", return_value=membership):
            return self.client.get(path)

    def test_member_cannot_query_another_actor(self) -> None:
        response = self._get("/api/audit?actor=someone-else", "member")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.store.calls, [])

    def test_member_query_is_forced_to_self(self) -> None:
        response = self._get("/api/audit", "member")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.store.calls[0][1]["actor"], "u1")

    def test_workspace_owner_can_query_workspace_actor_filter(self) -> None:
        response = self._get("/api/audit?actor=someone-else", "owner")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.store.calls[0][1]["actor"], "someone-else")

    def test_missing_membership_cannot_read_audit(self) -> None:
        response = self._get("/api/audit", None)
        self.assertEqual(response.status_code, 403)

    def test_unresolved_workspace_returns_401(self) -> None:
        with mock.patch("routes.audit.resolve_workspace", return_value=None):
            response = self.client.get("/api/audit")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.store.calls, [])

    def test_invalid_date_and_cursor_return_400(self) -> None:
        self.assertEqual(
            self._get("/api/audit?since=not-a-date", "owner").status_code, 400
        )
        self.assertEqual(
            self._get("/api/audit?cursor=@@@", "owner").status_code, 400
        )
        self.assertEqual(self.store.calls, [])

    def test_limit_is_clamped(self) -> None:
        self.assertEqual(self._get("/api/audit?limit=999", "owner").status_code, 200)
        self.assertEqual(self.store.calls[-1][1]["limit"], 200)
        self.assertEqual(self._get("/api/audit?limit=0", "owner").status_code, 200)
        self.assertEqual(self.store.calls[-1][1]["limit"], 1)


if __name__ == "__main__":
    unittest.main()
