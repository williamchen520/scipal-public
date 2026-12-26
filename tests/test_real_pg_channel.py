"""H11: a real PostgreSQL test channel, skipped when no DSN is configured."""

from __future__ import annotations

import os
import unittest
from tests.support.env_gate import env_gated

from services.db.pg_pool import core_connection


@env_gated(
    os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN"),
    "PostgreSQL DSN not configured",
)
class RealPGChannelTest(unittest.TestCase):
    def test_core_select_one(self) -> None:
        with core_connection() as conn:
            row = conn.execute("SELECT 1 AS n").fetchone()
        self.assertEqual(row["n"], 1)


if __name__ == "__main__":
    unittest.main()
