"""6B: shared integer clamping and ingest cap."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask

from contracts.limits import clamp_int
from routes.ingest import build_ingest_blueprint


class ClampTests(unittest.TestCase):
    def test_negative_and_huge_are_clamped(self) -> None:
        self.assertEqual(clamp_int("limit", 20, 1, 100, -1), 1)
        self.assertEqual(clamp_int("limit", 20, 1, 100, 10**9), 100)

    def test_invalid_uses_default(self) -> None:
        self.assertEqual(clamp_int("page", 1, 1, 10_000, "x"), 1)


class IngestCapTests(unittest.TestCase):
    def test_over_2000_ids_returns_413(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(build_ingest_blueprint(get_service=lambda: mock.Mock(), log=app.logger))
        body = {"pmc_ids": [f"PMC{i}" for i in range(2001)]}
        with mock.patch.dict(os.environ, {"SCIPAL_INTERNAL_TOKEN": "t"}):
            response = app.test_client().post(
                "/api/ingest", json=body, headers={"X-SCIPAL-Internal-Token": "t"}
            )
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
