"""6A-2: bounded async executor and parse admission timers."""

from __future__ import annotations

import threading
import unittest
from pathlib import Path
from unittest import mock

from build_db import parse_service
from services.runtime import async_tasks


class AsyncExecutorTests(unittest.TestCase):
    def test_capacity_error_when_slots_full(self) -> None:
        with mock.patch.object(async_tasks._SLOTS, "acquire", return_value=False):
            with self.assertRaises(async_tasks.AsyncCapacityError):
                async_tasks.submit_background(lambda: None)

    def test_task_runs_and_releases_slot(self) -> None:
        done = threading.Event()
        async_tasks.submit_background(done.set)
        self.assertTrue(done.wait(2))


class ParseAdmissionTests(unittest.TestCase):
    def test_full_slots_raise_busy(self) -> None:
        with mock.patch.object(parse_service._parse_slots, "acquire", return_value=False):
            with self.assertRaises(parse_service.ParseBusy):
                parse_service.parse_and_store(Path("."), "x.pdf", "x.pdf")

    def test_lock_timeout_raises_busy_and_releases_slot(self) -> None:
        slots = mock.Mock()
        slots.acquire.return_value = True
        lock = mock.Mock()
        lock.acquire.return_value = False
        with mock.patch.object(parse_service, "_parse_slots", slots):
            with mock.patch.object(parse_service, "_parse_lock", lock):
                with self.assertRaises(parse_service.ParseBusy):
                    parse_service.parse_and_store(Path("."), "x.pdf", "x.pdf")
        slots.release.assert_called_once()


if __name__ == "__main__":
    unittest.main()
