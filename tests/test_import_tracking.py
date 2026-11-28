"""P2.4 ImportSession -> P7 tracking bridge."""

from __future__ import annotations

import unittest
from unittest import mock

from services.imports import tracking


class _Store:
    def __init__(self):
        self.calls = []

    def create_batch(self, *args, **kwargs):
        self.calls.append(("create_batch", args))

    def get_batch(self, batch_id):
        return None

    def add_item(self, *args, **kwargs):
        self.calls.append(("add_item", args))
        return 7

    def add_finding(self, *args, **kwargs):
        self.calls.append(("add_finding", args))

    def finish_batch(self, *args, **kwargs):
        self.calls.append(("finish_batch", args))


class TrackingBridgeTests(unittest.TestCase):
    def test_disabled_does_nothing(self) -> None:
        with mock.patch.object(tracking, "enabled", return_value=False):
            self.assertFalse(tracking.sync_finished({"import_id": "imp"}))

    def test_finished_writes_batch_items_findings(self) -> None:
        store = _Store()
        payload = {
            "import_id": "imp_1",
            "origin": "dsh",
            "items": [
                {"item_id": "i1", "status": "built", "source_uri": "a.xml", "parsed_json": {"paper_id": "p1"}},
                {"item_id": "i2", "status": "needs_review", "error": "abstract too short", "error_code": "abstract_too_short"},
                {"item_id": "i3", "status": "failed", "error": "parse error", "error_code": "parse_error"},
            ],
        }
        with mock.patch.object(tracking, "enabled", return_value=True), mock.patch.object(tracking, "_store", return_value=store):
            self.assertTrue(tracking.sync_finished(payload))
        names = [name for name, _ in store.calls]
        self.assertIn("create_batch", names)
        self.assertEqual(names.count("add_item"), 3)
        self.assertEqual(names.count("add_finding"), 2)
        self.assertEqual(names[-1], "finish_batch")
        summary = store.calls[-1][1][1]
        self.assertEqual(summary, {"clean": 1, "warning": 0, "needs_review": 1, "duplicate": 0, "rejected": 1})


if __name__ == "__main__":
    unittest.main()
