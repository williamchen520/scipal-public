"""M-10 + L-8: atomic, shared, username/IP login rate limiting."""

from __future__ import annotations

import os
import threading
import time
import unittest
from unittest import mock

from flask import Flask

from routes.tenancy import build_tenancy_blueprint
from services.db.login_rate_limit_store import (
    InMemoryLoginLimiter,
    LoginLimiterUnavailable,
    PgLoginLimiter,
)
from services.security import login_limiter


def _ok_user(username: str) -> dict:
    return {"user_id": "u1", "username": username, "email": None, "is_admin": False}


class _FakeResult:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class _FakeConnection:
    def __init__(self, rows=()):
        self.rows = list(rows)
        self.calls = []
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.committed = exc_type is None
        return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        row = self.rows.pop(0) if self.rows else None
        return _FakeResult(row)


class LoginRateLimitStoreTests(unittest.TestCase):
    def test_in_memory_reserve_is_atomic_under_concurrency(self) -> None:
        store = InMemoryLoginLimiter()
        barrier = threading.Barrier(20)
        decisions = []
        lock = threading.Lock()

        def worker() -> None:
            barrier.wait()
            decision = store.reserve("user", "alice", limit=5, window=300)
            with lock:
                decisions.append(decision)

        threads = [threading.Thread(target=worker) for _ in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)

        self.assertEqual(len(decisions), 20)
        self.assertEqual(sum(1 for item in decisions if item.allowed), 5)
        self.assertEqual(max(item.count for item in decisions), 20)

    def test_window_expiry_ends_the_block(self) -> None:
        store = InMemoryLoginLimiter()
        for _ in range(5):
            self.assertTrue(
                store.reserve("user", "alice", limit=5, window=300, now=1000).allowed
            )
        blocked = store.reserve("user", "alice", limit=5, window=300, now=1001)
        self.assertFalse(blocked.allowed)
        self.assertEqual(blocked.count, 6)
        after_window = store.reserve(
            "user", "alice", limit=5, window=300, now=1301
        )
        self.assertTrue(after_window.allowed)
        self.assertEqual(after_window.count, 1)

    def test_clear_and_release_semantics(self) -> None:
        store = InMemoryLoginLimiter()
        for _ in range(3):
            store.reserve("user", "alice", limit=5, window=300)
        store.clear("user", "alice")
        self.assertEqual(
            store.reserve("user", "alice", limit=5, window=300).count, 1
        )

        for _ in range(2):
            store.reserve("ip", "10.0.0.1", limit=3, window=900)
        store.release("ip", "10.0.0.1", window=900)
        third = store.reserve("ip", "10.0.0.1", limit=3, window=900)
        self.assertTrue(third.allowed)
        self.assertEqual(third.count, 2)

    def test_pg_reserve_is_one_upsert_and_hashes_the_key(self) -> None:
        conn = _FakeConnection([{"failures": 6, "retry_after": 12.5}])
        store = PgLoginLimiter(lambda: conn, prune_probability=0)
        decision = store.reserve("user", "Alice", limit=5, window=300)

        self.assertFalse(decision.allowed)
        self.assertEqual(decision.count, 6)
        self.assertEqual(decision.retry_after, 12.5)
        self.assertTrue(conn.committed)
        self.assertEqual(len(conn.calls), 1)
        sql, params = conn.calls[0]
        self.assertIn("ON CONFLICT (scope, key_hash)", sql)
        self.assertIn("RETURNING failures", sql)
        self.assertEqual(params[0], "user")
        self.assertEqual(len(params[1]), 64)
        self.assertNotIn("alice", " ".join(str(item) for item in params).lower())
        self.assertEqual(params[2:], (300.0, 300.0, 300.0))

    def test_pg_clear_and_release_use_digested_keys(self) -> None:
        conn = _FakeConnection()
        store = PgLoginLimiter(lambda: conn, prune_probability=0)
        store.clear("user", "Alice")
        store.release("ip", "10.0.0.1", window=900)

        self.assertEqual(len(conn.calls), 2)
        for _, params in conn.calls:
            self.assertEqual(len(params[1]), 64)
        self.assertIn("failures - 1", conn.calls[1][0])
        self.assertEqual(conn.calls[1][1][2], 900.0)

    def test_pg_store_errors_fail_closed(self) -> None:
        store = PgLoginLimiter(lambda: (_ for _ in ()).throw(RuntimeError("down")))
        with self.assertRaises(LoginLimiterUnavailable):
            store.reserve("user", "alice", limit=5, window=300)


class LoginRateLimitRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = InMemoryLoginLimiter()
        store_patch = mock.patch.object(login_limiter, "_STORE", self.store)
        store_patch.start()
        self.addCleanup(store_patch.stop)
        env_patch = mock.patch.dict(
            os.environ,
            {
                "SCIPAL_LOGIN_MAX_FAILURES": "5",
                "SCIPAL_LOGIN_WINDOW_SECONDS": "300",
                "SCIPAL_LOGIN_IP_MAX_FAILURES": "30",
                "SCIPAL_LOGIN_IP_WINDOW_SECONDS": "900",
            },
            clear=False,
        )
        env_patch.start()
        self.addCleanup(env_patch.stop)
        self.app = Flask(__name__)
        self.app.secret_key = "test-secret"
        self.app.register_blueprint(build_tenancy_blueprint(db_path="unused.db"))

    def login(self, username: str, password: str, ip: str = "127.0.0.1"):
        client = self.app.test_client()
        client.environ_base["REMOTE_ADDR"] = ip
        return client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )

    @staticmethod
    def fake_auth(username, password, **kwargs):
        return _ok_user(username) if password == "right" else None

    def patch_auth(self, side_effect=None):
        auth = mock.patch(
            "routes.tenancy.authenticate",
            side_effect=side_effect or self.fake_auth,
        )
        workspaces = mock.patch("routes.tenancy.list_workspaces", return_value=[])
        mock_auth = auth.start()
        workspaces.start()
        self.addCleanup(auth.stop)
        self.addCleanup(workspaces.stop)
        return mock_auth

    def test_five_failures_then_429_with_retry_after(self) -> None:
        self.patch_auth(side_effect=lambda *args, **kwargs: None)
        for _ in range(5):
            self.assertEqual(self.login("alice", "wrong").status_code, 401)
        blocked = self.login("alice", "wrong")
        self.assertEqual(blocked.status_code, 429)
        self.assertGreaterEqual(int(blocked.headers["Retry-After"]), 1)
        self.assertEqual(self.login("alice", "right").status_code, 429)

    def test_ip_dimension_blocks_many_usernames_from_one_address(self) -> None:
        self.patch_auth(side_effect=lambda *args, **kwargs: None)
        with mock.patch.dict(os.environ, {"SCIPAL_LOGIN_IP_MAX_FAILURES": "3"}):
            for index in range(3):
                response = self.login(f"user{index}", "wrong", ip="10.0.0.9")
                self.assertEqual(response.status_code, 401)
            blocked = self.login("user3", "wrong", ip="10.0.0.9")
            self.assertEqual(blocked.status_code, 429)
            other_ip = self.login("user3", "wrong", ip="10.0.0.10")
            self.assertEqual(other_ip.status_code, 401)

    def test_username_dimension_blocks_across_addresses(self) -> None:
        self.patch_auth(side_effect=lambda *args, **kwargs: None)
        for index in range(5):
            self.assertEqual(
                self.login("alice", "wrong", ip=f"10.0.1.{index}").status_code, 401
            )
        blocked = self.login("alice", "wrong", ip="10.0.1.50")
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(
            self.login("bob", "wrong", ip="10.0.1.51").status_code, 401
        )

    def test_success_clears_username_counter(self) -> None:
        self.patch_auth()
        for _ in range(4):
            self.assertEqual(self.login("alice", "wrong").status_code, 401)
        self.assertEqual(self.login("alice", "right").status_code, 200)
        for _ in range(5):
            self.assertEqual(self.login("alice", "wrong").status_code, 401)
        self.assertEqual(self.login("alice", "wrong").status_code, 429)

    def test_success_refunds_ip_reservation_but_keeps_failures(self) -> None:
        self.patch_auth()
        with mock.patch.dict(os.environ, {"SCIPAL_LOGIN_IP_MAX_FAILURES": "3"}):
            self.assertEqual(self.login("alice", "wrong").status_code, 401)
            self.assertEqual(self.login("alice", "wrong").status_code, 401)
            self.assertEqual(self.login("alice", "right").status_code, 200)
            self.assertEqual(self.login("alice", "wrong").status_code, 401)
            self.assertEqual(self.login("alice", "wrong").status_code, 429)

    def test_concurrent_requests_only_verify_five_passwords(self) -> None:
        calls = []
        calls_lock = threading.Lock()
        barrier = threading.Barrier(20)

        def slow_failure(*args, **kwargs):
            with calls_lock:
                calls.append(threading.get_ident())
            time.sleep(0.02)
            return None

        self.patch_auth(side_effect=slow_failure)
        statuses = []
        status_lock = threading.Lock()

        def worker() -> None:
            barrier.wait()
            response = self.login("alice", "wrong", ip="127.0.0.1")
            with status_lock:
                statuses.append(response.status_code)

        threads = [threading.Thread(target=worker) for _ in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)

        self.assertEqual(sorted(statuses), [401] * 5 + [429] * 15)
        self.assertEqual(len(calls), 5)

    def test_limiter_unavailable_fails_closed_without_password_check(self) -> None:
        class Unavailable:
            def reserve(self, *args, **kwargs):
                raise LoginLimiterUnavailable("down")

        auth = self.patch_auth(side_effect=lambda *args, **kwargs: None)
        with mock.patch.object(login_limiter, "_STORE", Unavailable()):
            response = self.login("alice", "right")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["error"], "login temporarily unavailable")
        self.assertEqual(auth.call_count, 0)


if __name__ == "__main__":
    unittest.main()
