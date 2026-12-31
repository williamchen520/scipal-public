"""M-3: auth-disabled mode is limited to explicit loopback development."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from api_server_factory import AppConfig, create_app
from services.security.enforcement import validate_auth_configuration


class AuthConfigurationTests(unittest.TestCase):
    def test_auth_disabled_is_rejected_in_production(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_AUTH_REQUIRED": "0", "SCIPAL_ENV": "production"},
            clear=False,
        ):
            with self.assertRaises(RuntimeError):
                validate_auth_configuration()

    def test_auth_disabled_is_rejected_on_non_loopback(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_AUTH_REQUIRED": "0", "SCIPAL_ENV": "development"},
            clear=False,
        ):
            with self.assertRaises(RuntimeError):
                validate_auth_configuration("0.0.0.0")

    def test_auth_disabled_on_loopback_warns_and_allows(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_AUTH_REQUIRED": "0", "SCIPAL_ENV": "development"},
            clear=False,
        ), self.assertLogs("services.security.enforcement", level="WARNING") as logs:
            validate_auth_configuration("127.0.0.1")
        self.assertTrue(any("SCIPAL_AUTH_REQUIRED=0" in line for line in logs.output))

    def test_auth_enabled_allows_any_host(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_AUTH_REQUIRED": "1", "SCIPAL_ENV": "production"},
            clear=False,
        ):
            validate_auth_configuration("0.0.0.0")

    def test_create_app_invokes_auth_configuration_validation(self) -> None:
        with mock.patch(
            "services.security.enforcement.validate_auth_configuration"
        ) as validate, mock.patch("services.tenancy.bootstrap_default_workspace"), \
             mock.patch("services.db.env_guard.check_env"):
            create_app(
                AppConfig(
                    strict_env=False,
                    bootstrap_tenancy=False,
                    load_plugins=False,
                )
            )
        validate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
