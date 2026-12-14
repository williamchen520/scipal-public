"""P5 read-router tests (PostgreSQL only)."""

from __future__ import annotations

import unittest
from pathlib import Path

from services.db.read_router import ReadRouter


class FakePG:
    def __init__(self, rows=None, error=None):
        self.rows = rows or []
        self.error = error

    def execute(self, sql, params=None):
        if self.error:
            raise self.error
        return self

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return {"n": len(self.rows)}

    def close(self):
        pass


class DetailFakePG:
    def execute(self, sql, params=None):
        return self

    def fetchone(self):
        return {"paper_id": "p1", "title": "PG detail", "workspace_id": "ws"}

    def fetchall(self):
        return [{"paper_id": "p2", "title": "Neighbor", "year": 2024, "confidence": 0.9}]

    def close(self):
        pass


class ReadRouterTests(unittest.TestCase):
    def test_list_uses_postgres(self) -> None:
        router = ReadRouter(
            Path("unused.db"),
            pg_dsn="x",
            connector=lambda: FakePG([{"paper_id": "p1", "title": "PG"}]),
        )
        result = router.list_papers("ws", canary_key="k")
        self.assertEqual(result.backend, "postgres")
        self.assertEqual(result.rows[0]["title"], "PG")

    def test_list_pagination_filters(self) -> None:
        class CapturePG(FakePG):
            def __init__(self):
                super().__init__([{"paper_id": "p1", "title": "PG"}])
                self.calls = []

            def execute(self, sql, params=None):
                self.calls.append((sql, params))
                return self

        pg = CapturePG()
        router = ReadRouter(Path("unused.db"), pg_dsn="x", connector=lambda: pg)
        result = router.list_papers(
            "ws",
            q="crispr",
            license_value="CC BY",
            retracted="only",
            sort="title",
            limit=50,
            offset=10,
        )
        self.assertEqual(result.total, 1)
        list_sql, list_params = pg.calls[0]
        self.assertIn("ILIKE", list_sql)
        self.assertIn("LIMIT", list_sql)
        self.assertIn("ORDER BY title", list_sql)
        self.assertEqual(list_params[-2:], (50, 10))

    def test_pg_error_is_returned_not_fallback(self) -> None:
        router = ReadRouter(
            Path("unused.db"),
            pg_dsn="x",
            connector=lambda: FakePG(error=RuntimeError("down")),
        )
        result = router.list_papers("ws", canary_key="k")
        self.assertEqual(result.backend, "postgres")
        self.assertEqual(result.rows, [])
        self.assertIn("down", result.error)

    def test_detail_uses_postgres(self) -> None:
        router = ReadRouter(
            Path("unused.db"),
            pg_dsn="x",
            connector=lambda: DetailFakePG(),
        )
        result = router.paper_detail("p1", "ws", canary_key="k")
        self.assertEqual(result.backend, "postgres")
        self.assertEqual(result.payload["paper"]["paper_id"], "p1")
        self.assertEqual(len(result.payload["cites"]), 1)


if __name__ == "__main__":
    unittest.main()
