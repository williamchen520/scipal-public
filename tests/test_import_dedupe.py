from __future__ import annotations
import unittest
from services.imports.paper_build import find_existing_paper_id

class _Row:
    def __init__(self, value): self.value=value
    def __getitem__(self, item): return self.value

class _FakeConn:
    def __init__(self, row=None): self.row=row; self.calls=[]
    def execute(self, sql, params):
        self.calls.append((sql,params)); return self
    def fetchone(self): return self.row

class _SeqConn:
    def __init__(self, rows): self.rows=list(rows); self.calls=[]
    def execute(self, sql, params): self.calls.append((sql,params)); return self
    def fetchone(self): return self.rows.pop(0) if self.rows else None


class DedupeTests(unittest.TestCase):
    def test_reuses_existing_doi_paper(self):
        conn=_FakeConn(_Row("paper_existing"))
        self.assertEqual(find_existing_paper_id(conn,"10.1/x","paper_new"),"paper_existing")
    def test_no_doi_keeps_fallback(self):
        conn=_FakeConn(_Row("paper_existing"))
        self.assertEqual(find_existing_paper_id(conn,"","paper_new"),"paper_new")
        self.assertEqual(conn.calls,[])
    def test_new_doi_keeps_fallback(self):
        conn=_FakeConn(None)
        self.assertEqual(find_existing_paper_id(conn,"10.1/new","paper_new"),"paper_new")

    def test_content_hash_reuses_existing(self):
        conn=_SeqConn([_Row("paper_hash")])
        self.assertEqual(
            find_existing_paper_id(conn, "", "paper_new", content_hash="abc"),
            "paper_hash",
        )

    def test_source_uri_reuses_existing(self):
        conn=_SeqConn([_Row("paper_source")])
        self.assertEqual(
            find_existing_paper_id(conn, "", "paper_new", source_kind="jats", source_uri="a.xml"),
            "paper_source",
        )

if __name__ == "__main__": unittest.main()
