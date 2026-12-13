"""Immutable raw-document store and paper-source provenance."""

from __future__ import annotations

import os

import psycopg

from .records import RawDocument, SourceRecord


class RawStore:
    def __init__(self, dsn: str | None = None, conn=None):
        self.dsn = dsn or os.environ.get("SCIPAL_PG_OWNER_DSN", "")
        self._conn = conn

    def _connection(self):
        if self._conn is not None:
            return self._conn
        if not self.dsn:
            raise RuntimeError("SCIPAL_PG_OWNER_DSN is required")
        from services.db.pg_pool import pg_connection

        return pg_connection(self.dsn)

    def save(self, raw: RawDocument) -> str:
        """Store a payload once per (source, source_id, raw_hash)."""
        conn = self._connection()
        try:
            conn.execute(
                """
                INSERT INTO raw_documents
                    (raw_id, source, source_id, content_type, raw_hash,
                     raw_payload, license, fetched_at, schema_version)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (source, source_id, raw_hash) DO NOTHING
                """,
                (
                    raw.raw_id,
                    raw.source,
                    raw.source_id,
                    raw.content_type,
                    raw.raw_hash,
                    psycopg.Binary(raw.payload),
                    raw.license,
                    raw.fetched_at,
                    raw.schema,
                ),
            )
            if self._conn is None:
                conn.commit()
        finally:
            if self._conn is None:
                conn.close()
        return raw.raw_id

    def link_paper(
        self,
        *,
        paper_id: str,
        raw: RawDocument,
        record: SourceRecord,
        is_primary: bool = False,
    ) -> None:
        conn = self._connection()
        try:
            conn.execute(
                """
                INSERT INTO paper_sources
                    (source_id, paper_id, source_kind, source_uri, content_hash,
                     parser, parser_version, is_primary, retrieved_at, metadata, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, now())
                ON CONFLICT (source_id) DO UPDATE SET
                    paper_id = EXCLUDED.paper_id,
                    source_kind = EXCLUDED.source_kind,
                    source_uri = EXCLUDED.source_uri,
                    content_hash = EXCLUDED.content_hash,
                    parser = EXCLUDED.parser,
                    parser_version = EXCLUDED.parser_version,
                    is_primary = EXCLUDED.is_primary,
                    retrieved_at = EXCLUDED.retrieved_at,
                    metadata = EXCLUDED.metadata
                """,
                (
                    raw.source_key,
                    paper_id,
                    record.source_schema or record.source,
                    raw.source_uri,
                    record.raw_hash,
                    record.source,
                    record.parser_version,
                    is_primary,
                    record.fetched_at,
                    __import__("json").dumps(
                        {
                            "source_id": record.source_id,
                            "doi": record.doi,
                            "pmcid": record.pmcid,
                            "pmid": record.pmid,
                            "article_type": record.article_type,
                            "full_text_level": record.full_text_level,
                            "license": record.license,
                        },
                        ensure_ascii=False,
                    ),
                ),
            )
            if self._conn is None:
                conn.commit()
        finally:
            if self._conn is None:
                conn.close()
