"""P0.22: runtime Operation/idempotency storage helpers."""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from services.runtime.operations import (
    OperationError,
    operation_request_hash,
    receipt_hash,
    require_transition,
    validate_operation,
)
from services.runtime.operations import OperationRegistry


def operation_payload(**overrides):
    data = {
        "task_id": "task_1",
        "attempt_id": "attempt_1",
        "tool_release_id": "scanpy.pbmc3k@1.0.0",
        "effect_class": "external_side_effect",
        "idempotency_key": "op-key-1",
        "input_digest": "sha256:" + "a" * 64,
    }
    data.update(overrides)
    return data


class RuntimeOperationContractTest(unittest.TestCase):
    def test_validate_operation(self):
        value = validate_operation(operation_payload())
        self.assertEqual(value["effect_class"], "external_side_effect")
        self.assertEqual(value["task_id"], "task_1")
        self.assertTrue(value["request_hash"].startswith("sha256:"))

    def test_invalid_effect_class_rejected(self):
        with self.assertRaises(OperationError) as ctx:
            validate_operation(operation_payload(effect_class="magic"))
        self.assertEqual(ctx.exception.code, "invalid_effect_class")

    def test_idempotency_key_and_request_hash_detect_different_input(self):
        first = validate_operation(operation_payload())
        second = validate_operation(operation_payload(input_digest="sha256:" + "b" * 64))
        self.assertEqual(first["idempotency_key"], second["idempotency_key"])
        self.assertNotEqual(first["request_hash"], second["request_hash"])

    def test_transition_allows_unknown_outcome_reconcile(self):
        require_transition("dispatched", "unknown_outcome")
        require_transition("unknown_outcome", "committed")
        require_transition("dispatched", "unknown_outcome")
        with self.assertRaises(OperationError):
            require_transition("committed", "dispatched")

    def test_receipt_hash_stable(self):
        receipt = {"status": "committed", "external_operation_id": "job-7"}
        self.assertEqual(receipt_hash(receipt), receipt_hash(dict(receipt)))
        self.assertTrue(receipt_hash(receipt).startswith("sha256:"))

    def test_migration_has_operation_contract(self):
        text = Path("deploy/sql/129_runtime_operations.sql").read_text(encoding="utf-8")
        for field in (
            "runtime_operations", "runtime_operation_attempts", "runtime_receipts",
            "idempotency_key", "effect_class", "unknown_outcome", "receipt_hash",
        ):
            self.assertIn(field, text)
        self.assertIn("UNIQUE INDEX", text.upper())
        self.assertIn("GRANT", text.upper())

    def test_empty_idempotency_key_rejected(self):
        with self.assertRaises(OperationError):
            validate_operation(operation_payload(idempotency_key=""))

    def test_retry_migration_tracks_explicit_retry(self):
        text = Path("deploy/sql/131_runtime_operation_retry.sql").read_text(encoding="utf-8")
        self.assertIn("retry_count", text)


class _Result:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class _FakeOperationConnection:
    def __init__(self, existing=None, updated_status=None):
        self.existing = existing
        self.updated_status = updated_status
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        normalized = " ".join(sql.split())
        if normalized.startswith("SET "):
            return _Result(None)
        if "INSERT INTO runtime_operations" in normalized:
            if self.existing is not None:
                return _Result(None)
            return _Result({
                "workspace_id": params[0],
                "operation_id": params[1],
                "task_id": params[2],
                "attempt_id": params[3],
                "tool_release_id": params[4],
                "effect_class": params[5],
                "idempotency_key": params[6],
                "request_hash": params[7],
                "status": "requested",
                "created_by": params[8],
            })
        if "SELECT * FROM runtime_operations" in normalized:
            return _Result(self.existing)
        if "UPDATE runtime_operations" in normalized:
            row = dict(self.existing or {})
            if self.updated_status:
                row["status"] = self.updated_status
            return _Result(row)
        return _Result(None)

    def commit(self):
        return None


class OperationRegistryPersistenceTest(unittest.TestCase):
    def _run(self, connection, payload):
        with mock.patch("services.runtime.operations.core_connection", return_value=connection), \
             mock.patch("services.runtime.operations.set_search_path", return_value=None):
            return OperationRegistry().create_or_get("ws_1", "u1", payload)

    def test_creates_new_operation(self):
        connection = _FakeOperationConnection()
        result = self._run(connection, operation_payload())
        self.assertTrue(result["created"])
        self.assertEqual(result["operation"]["idempotency_key"], "op-key-1")
        self.assertEqual(result["operation"]["status"], "requested")

    def test_reuses_existing_operation_after_restart(self):
        payload = operation_payload()
        existing = {
            "workspace_id": "ws_1", "operation_id": "op_existing",
            "task_id": "task_1", "effect_class": "external_side_effect",
            "idempotency_key": "op-key-1",
            "request_hash": operation_request_hash(payload),
            "status": "requested",
        }
        connection = _FakeOperationConnection(existing=existing)
        result = self._run(connection, payload)
        self.assertFalse(result["created"])
        self.assertEqual(result["operation"]["operation_id"], "op_existing")

    def test_conflicting_request_is_rejected(self):
        payload = operation_payload()
        existing = {
            "operation_id": "op_existing",
            "idempotency_key": "op-key-1",
            "request_hash": operation_request_hash(operation_payload(input_digest="sha256:" + "b" * 64)),
            "status": "requested",
        }
        connection = _FakeOperationConnection(existing=existing)
        with self.assertRaises(OperationError) as ctx:
            self._run(connection, payload)
        self.assertEqual(ctx.exception.code, "idempotency_conflict")


class _ReadResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class _FakeReadConnection:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=()):
        normalized = " ".join(sql.split())
        if "runtime_operation_attempts" in normalized:
            return _ReadResult([{"attempt": 1, "status": "committed"}])
        if "runtime_receipts" in normalized:
            return _ReadResult([{"receipt_id": "rcpt_1", "receipt_json": {"ok": True}}])
        return _ReadResult([{
            "operation_id": "op_1", "idempotency_key": "op-key-1",
            "status": "committed", "effect_class": "external_side_effect",
        }])


class OperationReadModelTest(unittest.TestCase):
    def test_list_operations(self):
        with mock.patch("services.runtime.operations.core_connection", return_value=_FakeReadConnection()), \
             mock.patch("services.runtime.operations.set_search_path", return_value=None):
            rows = OperationRegistry().list("ws_1", status="committed", task_id="task_1")
        self.assertEqual(rows[0]["operation_id"], "op_1")

    def test_invalid_status_rejected(self):
        with mock.patch("services.runtime.operations.core_connection", return_value=_FakeReadConnection()), \
             mock.patch("services.runtime.operations.set_search_path", return_value=None):
            with self.assertRaises(OperationError):
                OperationRegistry().list("ws_1", status="bogus")

    def test_detail_includes_attempts_and_receipts(self):
        with mock.patch("services.runtime.operations.core_connection", return_value=_FakeReadConnection()), \
             mock.patch("services.runtime.operations.set_search_path", return_value=None):
            detail = OperationRegistry().get_detail("ws_1", "op_1")
        self.assertEqual(detail["operation"]["operation_id"], "op_1")
        self.assertEqual(detail["attempts"][0]["attempt"], 1)
        self.assertEqual(detail["receipts"][0]["receipt_id"], "rcpt_1")


class OperationWriteSemanticsTest(unittest.TestCase):
    def _run(self, method, status, updated_status):
        existing = {
            "workspace_id": "ws_1", "operation_id": "op_1", "status": status,
            "idempotency_key": "op-key-1", "receipt_json": {"old": True},
        }
        connection = _FakeOperationConnection(existing=existing, updated_status=updated_status)
        with mock.patch("services.runtime.operations.core_connection", return_value=connection), \
             mock.patch("services.runtime.operations.set_search_path", return_value=None):
            return getattr(OperationRegistry(), method)("ws_1", "op_1")

    def test_retry_failed_operation(self):
        row = self._run("retry", "failed", "requested")
        self.assertEqual(row["status"], "requested")

    def test_retry_unknown_outcome_rejected(self):
        with self.assertRaises(OperationError) as ctx:
            self._run("retry", "unknown_outcome", "requested")
        self.assertEqual(ctx.exception.code, "retry_not_allowed")

    def test_cancel_requested_operation(self):
        row = self._run("cancel", "requested", "cancelled")
        self.assertEqual(row["status"], "cancelled")

    def test_cancel_committed_rejected(self):
        with self.assertRaises(OperationError) as ctx:
            self._run("cancel", "committed", "cancelled")
        self.assertEqual(ctx.exception.code, "cancel_not_possible")


class OperationAttemptPersistenceTest(unittest.TestCase):
    def test_mark_persists_attempt_and_receipt(self):
        existing = {
            "workspace_id": "ws_1", "operation_id": "op_1",
            "status": "dispatched", "retry_count": 1,
        }
        connection = _FakeOperationConnection(existing=existing, updated_status="committed")
        with mock.patch("services.runtime.operations.core_connection", return_value=connection), \
             mock.patch("services.runtime.operations.set_search_path", return_value=None):
            row = OperationRegistry().mark(
                "ws_1", "op_1", "committed",
                receipt={"runner_job_id": "job_1"}, external_operation_id="sched_1",
            )
        self.assertEqual(row["status"], "committed")
        attempt_sql = [
            (sql, params) for sql, params in connection.calls
            if "INSERT INTO runtime_operation_attempts" in " ".join(sql.split())
        ]
        receipt_sql = [
            (sql, params) for sql, params in connection.calls
            if "INSERT INTO runtime_receipts" in " ".join(sql.split())
        ]
        self.assertEqual(len(attempt_sql), 1)
        self.assertEqual(attempt_sql[0][1][2], 2)
        self.assertEqual(attempt_sql[0][1][3], "committed")
        self.assertEqual(len(receipt_sql), 1)
        self.assertEqual(receipt_sql[0][1][2], "op_1")


if __name__ == "__main__":
    unittest.main()
