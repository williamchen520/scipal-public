"""Systematic review project ownership (W1 1C)."""
from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask

from routes.systematic_review import build_systematic_review_blueprint


class SystematicOwnershipTest(unittest.TestCase):
    def test_other_workspace_project_is_404(self):
        app = Flask(__name__)
        app.register_blueprint(build_systematic_review_blueprint(db_path="unused", log=app.logger))
        client = app.test_client()
        with mock.patch("routes.systematic_review.pg_systematic.can_access", return_value=False):
            self.assertEqual(client.get("/api/review-projects/p1").status_code, 404)


if __name__ == "__main__":
    unittest.main()
