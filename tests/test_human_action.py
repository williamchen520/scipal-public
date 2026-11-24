"""Human confirmation guard tests."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden, ServiceUnavailable

from services.security.human_action import HEADER, TOKEN_ENV, require_human_action

app = Flask(__name__)


class HumanActionTests(unittest.TestCase):
    def test_missing_configuration_fails_closed(self) -> None:
        with mock.patch.dict(os.environ, {TOKEN_ENV: ""}, clear=False):
            with app.test_request_context(headers={HEADER: "x"}):
                with self.assertRaises(ServiceUnavailable):
                    require_human_action()

    def test_wrong_or_missing_token_is_forbidden(self) -> None:
        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}, clear=False):
            with app.test_request_context(headers={HEADER: "wrong"}):
                with self.assertRaises(Forbidden):
                    require_human_action()
            with app.test_request_context(headers={}):
                with self.assertRaises(Forbidden):
                    require_human_action()

    def test_correct_token_passes(self) -> None:
        with mock.patch.dict(os.environ, {TOKEN_ENV: "secret"}, clear=False):
            with app.test_request_context(headers={HEADER: "secret"}):
                require_human_action()


if __name__ == "__main__":
    unittest.main()
