"""Independent tool-docs RagInstance built on the shared literature engine.

Build: Markdown -> sections -> literature Chunker -> embeddings -> owned DB.
Search: literature PGParagraphRetriever / PGVectorParagraphSearch, pointed at
tool_docs' own schema/tables. This module never reads the literature tables.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import psycopg

from config.paths import EMBEDDING_MODEL, EMBEDDING_REVISION
from services.rag_engine.config import RagInstanceConfig, tool_docs_config
from services.search.chunker import Chunker
from services.search.pg_paragraph_retriever import PGParagraphRetriever
from services.search.pg_vector import PGVectorParagraphSearch

_HEADING = re.compile(r"^(#{1,4})\s+(.+?)\s*$")


def markdown_sections(markdown: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    stack: list[str] = []
    body: list[str] = []
    in_fence = False

    def flush() -> None:
        text = "\n".join(body).strip()
        if text:
            sections.append((" > ".join(stack), text))
        body.clear()

    for line in markdown.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            body.append(line)
            continue
        match = None if in_fence else _HEADING.match(line)
        if match:
            flush()
            level = len(match.group(1))
            stack = stack[: level - 1]
            stack.append(match.group(2).strip())
        else:
            body.append(line)
    flush()
    return sections


def markdown_paragraphs(path: Path, *, tool_id: str, tool_version: str) -> tuple[str, list[dict[str, Any]]]:
    text = path.read_text(encoding="utf-8")
    key = f"{tool_id}|{tool_version}|{path.as_posix()}".encode("utf-8")
    doc_id = "td_" + hashlib.sha1(key).hexdigest()[:20]
    paragraphs = []
    index = 0
    for heading, body in markdown_sections(text):
        # The shared literature Chunker works on paragraph records. Split a
        # Markdown section on blank lines first; it will pack paragraphs and
        # only fall back to a single oversized paragraph when necessary.
        for part in [part.strip() for part in re.split(r"\n\s*\n", body) if part.strip()]:
            paragraphs.append({
                "para_id": f"{doc_id}_p{index:04d}",
                "paper_id": doc_id, "section_level1": heading or "", "section_level2": "",
                "text": part, "sequence": index, "page": None,
            })
            index += 1
    return doc_id, paragraphs


class ToolDocsEngine:
    """One independent tool_docs instance; shared code, private storage."""

    def __init__(self, config: RagInstanceConfig | None = None, *, dsn: str = "",
                 model: Any = None, device: str = "cpu") -> None:
        self.config = config or tool_docs_config()
        self.dsn = dsn or self.config.dsn()
        if not self.dsn:
            raise ValueError(f"{self.config.dsn_env} is required")
        self.tables = self.config.tables
        self.retriever = PGParagraphRetriever(self.dsn, tables=self.tables)
        self.vector = PGVectorParagraphSearch(self.dsn, tables=self.tables)
        self._model = model
        self.device = device

    def _embed(self, texts: list[str]) -> list[list[float]]:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(EMBEDDING_MODEL, revision=EMBEDDING_REVISION if "/" in EMBEDDING_MODEL else None, device=self.device)
        return [list(map(float, row)) for row in self._model.encode(texts, normalize_embeddings=True)]

    def ingest_markdown(self, path: str | Path, *, tool_id: str, tool_version: str,
                        doc_version: str = "", source_url: str = "", license: str = "") -> dict[str, Any]:
        path = Path(path)
        doc_id, paragraphs = markdown_paragraphs(path, tool_id=tool_id, tool_version=tool_version)
        chunks = Chunker(max_tokens=self.config.chunker_max_tokens, overlap=self.config.chunker_overlap).chunk_paragraphs(paragraphs)
        if not chunks:
            return {"doc_id": doc_id, "chunks": 0}
        texts = [chunk["text"] for chunk in chunks]
        vectors = self._embed(texts)
        if any(len(vector) != 768 for vector in vectors):
            raise ValueError("tool_docs embedding dimension must be 768")
        content_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        with psycopg.connect(self.dsn) as conn:
            conn.execute(f"DELETE FROM {self.tables.qualify("paragraph_embeddings")} WHERE paper_id=%s", (doc_id,))
            conn.execute(f"DELETE FROM {self.tables.qualify("paragraphs")} WHERE paper_id=%s", (doc_id,))
            conn.execute(
                f"INSERT INTO {self.tables.qualify("papers")} "
                "(paper_id,filename,title,duplicate_of,tool_id,tool_version,doc_version,source_kind,source_url,license,content_sha256) "
                "VALUES (%s,%s,%s,NULL,%s,%s,%s,'tool_doc',%s,%s,%s) "
                "ON CONFLICT (paper_id) DO UPDATE SET filename=EXCLUDED.filename,title=EXCLUDED.title,"
                "tool_id=EXCLUDED.tool_id,tool_version=EXCLUDED.tool_version,doc_version=EXCLUDED.doc_version,"
                "source_url=EXCLUDED.source_url,license=EXCLUDED.license,content_sha256=EXCLUDED.content_sha256,updated_at=now()",
                (doc_id, path.name, path.stem, tool_id, tool_version, doc_version, source_url, license, content_hash),
            )
            for sequence, (chunk, vector) in enumerate(zip(chunks, vectors)):
                para_id = chunk["chunk_id"]
                conn.execute(
                    f"INSERT INTO {self.tables.qualify("paragraphs")} "
                    "(para_id,paper_id,section_level1,section_level2,text,sequence,page) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    (para_id, doc_id, chunk.get("section_level1") or "", chunk.get("section_level2") or "",
                     chunk["text"], sequence, chunk.get("page")),
                )
                conn.execute(
                    f"INSERT INTO {self.tables.qualify("paragraph_embeddings")} (para_id,paper_id,embedding,model) "
                    f"VALUES (%s,%s,%s::vector,%s)",
                    (para_id, doc_id, "[" + ",".join(f"{v:.6f}" for v in vector) + "]", "bge-base-en-v1.5"),
                )
            conn.commit()
        return {"doc_id": doc_id, "chunks": len(chunks), "vectors": len(vectors)}

    def _document_meta(self) -> dict[str, dict[str, Any]]:
        with psycopg.connect(self.dsn) as conn:
            rows = conn.execute(
                f"SELECT paper_id,filename,title,tool_id,tool_version,doc_version,source_url,license FROM {self.tables.qualify("papers")}"
            ).fetchall()
        return {row[0]: {"paper_id": row[0], "filename": row[1], "title": row[2], "tool_id": row[3],
                         "tool_version": row[4], "doc_version": row[5], "source_url": row[6], "license": row[7]} for row in rows}

    def _fuse(self, fts: list[dict[str, Any]], vec: list[dict[str, Any]]) -> list[dict[str, Any]]:
        scores: dict[str, float] = {}
        records: dict[str, dict[str, Any]] = {}
        for rank, hit in enumerate(fts, 1):
            para_id = str(hit.get("para_id") or "")
            if para_id:
                scores[para_id] = scores.get(para_id, 0.0) + 1.0 / (60 + rank)
                records[para_id] = {"para_id": para_id, "paper_id": hit.get("paper_id"), "section_l1": hit.get("section_l1") or hit.get("section_level1"), "section_l2": hit.get("section_l2") or hit.get("section_level2"), "text": hit.get("text") or "", "fts_score": hit.get("score"), "vector_score": None}
        for rank, hit in enumerate(vec, 1):
            para_id = str(hit.get("para_id") or "")
            if para_id:
                scores[para_id] = scores.get(para_id, 0.0) + 1.0 / (60 + rank)
                if para_id not in records:
                    records[para_id] = {"para_id": para_id, "paper_id": hit.get("paper_id"), "section_l1": hit.get("section_level1"), "section_l2": hit.get("section_level2"), "text": hit.get("text") or "", "fts_score": None, "vector_score": hit.get("score")}
                else:
                    records[para_id]["vector_score"] = hit.get("score")
        return [{**records[key], "score": scores[key]} for key in sorted(scores, key=scores.get, reverse=True)]

    def counts(self) -> dict[str, int]:
        with psycopg.connect(self.dsn) as conn:
            docs = conn.execute(f"SELECT count(*) FROM {self.tables.qualify('papers')}").fetchone()[0]
            chunks = conn.execute(f"SELECT count(*) FROM {self.tables.qualify('paragraphs')}").fetchone()[0]
        return {"documents": int(docs), "chunks": int(chunks)}

    def search(self, query: str, *, top_k: int = 8, tool_id: str = "", tool_version: str = "") -> list[dict[str, Any]]:
        meta = self._document_meta()
        allowed = {pid for pid, item in meta.items()
                   if (not tool_id or item.get("tool_id") == tool_id) and (not tool_version or item.get("tool_version") == tool_version)}
        if not allowed:
            return []
        fetch_k = max(50, top_k * 4)
        fts = self.retriever.search(query, top_k=fetch_k)
        query_vector = self._embed([query])[0]
        vec = self.vector.search(query_vector, top_k=fetch_k)
        vec = [hit.as_dict() if hasattr(hit, "as_dict") else hit for hit in vec]
        fused = [hit for hit in self._fuse(fts, vec) if hit.get("paper_id") in allowed]
        result = []
        for hit in fused[:top_k]:
            item = meta.get(hit["paper_id"], {})
            result.append({**hit, "source_kind": "tool_doc", "tool_id": item.get("tool_id"), "tool_version": item.get("tool_version"), "doc_version": item.get("doc_version"), "source_url": item.get("source_url"), "license": item.get("license"), "title": item.get("title"), "path": item.get("filename")})
        return result
