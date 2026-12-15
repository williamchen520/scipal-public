"""Configuration for independent RAG engine instances.

D-RAG-001: share engine code, not runtime/data. Literature and tool_docs each
get their own DSN, schema/tables, provider and chains.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Mapping

_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _ident(value: str, name: str) -> str:
    value = str(value or "").strip()
    if value and not _IDENTIFIER.match(value):
        raise ValueError(f"invalid SQL identifier for {name}: {value!r}")
    return value


@dataclass(frozen=True)
class RagTables:
    """Table names for one RagInstance. Empty schema means search_path."""

    papers: str = "papers"
    paragraphs: str = "paragraphs"
    paragraph_embeddings: str = "paragraph_embeddings"
    schema: str = ""

    def __post_init__(self) -> None:
        for name in ("papers", "paragraphs", "paragraph_embeddings"):
            object.__setattr__(self, name, _ident(getattr(self, name), name))
            if not getattr(self, name):
                raise ValueError(f"{name} table is required")
        object.__setattr__(self, "schema", _ident(self.schema, "schema"))

    def qualify(self, name: str) -> str:
        # Accept either a logical slot (papers/paragraphs/paragraph_embeddings)
        # or an explicit table identifier.
        if name in {"papers", "paragraphs", "paragraph_embeddings"}:
            value = getattr(self, name)
        else:
            value = _ident(name, name)
        return f"{self.schema}.{value}" if self.schema else value


@dataclass(frozen=True)
class RagInstanceConfig:
    """One independent engine instance; no shared index or runtime state."""

    instance_id: str
    dsn_env: str
    tables: RagTables = field(default_factory=RagTables)
    embedding_model: str = ""
    chunker_max_tokens: int = 800
    chunker_overlap: int = 50
    provider: str = ""
    route: str = ""

    def dsn(self, environ: Mapping[str, str] | None = None) -> str:
        env = os.environ if environ is None else environ
        return str(env.get(self.dsn_env) or "").strip()


def literature_config() -> RagInstanceConfig:
    """Existing literature corpus; defaults preserve current behavior."""
    return RagInstanceConfig(
        instance_id="literature",
        dsn_env="SCIPAL_PG_CORPUS_DSN",
        tables=RagTables(),
        provider="literature",
        route="evidence_search",
    )


def tool_docs_config() -> RagInstanceConfig:
    """Independent tool-docs instance. Never shares the literature tables."""
    return RagInstanceConfig(
        instance_id="tool_docs",
        dsn_env="SCIPAL_TOOL_DOCS_DSN",
        tables=RagTables(
            papers="tool_documents",
            paragraphs="tool_doc_paragraphs",
            paragraph_embeddings="tool_doc_paragraph_embeddings",
            schema="tool_docs",
        ),
        provider="tool_docs",
        route="tool_doc_search",
    )
