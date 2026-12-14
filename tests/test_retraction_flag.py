"""P3: retraction flags denormalize onto papers."""

import unittest
from unittest import mock

from services.trust import retraction


class RetractionTest(unittest.TestCase):
    def test_retracted_flag_updates_paper(self) -> None:
        class PG:
            def __init__(self):
                self.sql = []

            def execute(self, sql, params=None):
                self.sql.append(sql)

            def commit(self):
                pass

            def close(self):
                pass

        pg = PG()
        with mock.patch.object(retraction, "_pg_enabled", return_value=True), \
             mock.patch("services.db.pg_pool.ingest_connection", return_value=pg):
            retraction.flag_paper(None, "p1", [{"flag_type": "retracted", "source": "openalex"}])
        joined = "\n".join(pg.sql)
        self.assertIn("UPDATE papers SET retracted=true", joined)


if __name__ == "__main__":
    unittest.main()
