from __future__ import annotations

import os
import unittest
from unittest import mock

from services.watch import discovery, pg_store


class WatchDiscoveryStoreTests(unittest.TestCase):
    def test_watch_store_is_always_postgres(self):
        with mock.patch.dict(os.environ, {"SCIPAL_WATCH_ALLOW_SQLITE_REPO": "1"}):
            self.assertIs(discovery._store(), pg_store)
            self.assertTrue(pg_store.enabled())


if __name__ == "__main__":
    unittest.main()
