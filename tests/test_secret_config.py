"""Secret and online search config regression."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from api_server_factory import AppConfig, create_app
from services.search.online_search import OnlineSearcher


class SecretConfigTest(unittest.TestCase):
    def test_production_requires_secret(self):
        with mock.patch.dict(os.environ, {"SCIPAL_ENV": "production"}, clear=False):
            os.environ.pop("SCIPAL_SECRET_KEY", None)
            with self.assertRaises(RuntimeError):
                create_app(AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False))

    def test_production_requires_url_secret(self):
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_ENV": "production", "SCIPAL_SECRET_KEY": "x" * 40},
            clear=False,
        ):
            os.environ.pop("SCIPAL_URL_SECRET", None)
            with self.assertRaises(RuntimeError):
                create_app(AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False))

    def test_placeholder_secret_rejected(self):
        with mock.patch.dict(os.environ, {"SCIPAL_SECRET_KEY": "replace-with-32-byte-random"}, clear=False):
            with self.assertRaises(RuntimeError):
                create_app(AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False))

    def test_online_searcher_defaults_to_env(self):
        with mock.patch.dict(os.environ, {"NCBI_API_KEY": "", "NCBI_EMAIL": ""}, clear=False):
            searcher = OnlineSearcher()
            self.assertEqual(searcher.api_key, "")
            self.assertEqual(searcher.email, "")
            self.assertFalse(searcher.verbose)


if __name__ == "__main__":
    unittest.main()
