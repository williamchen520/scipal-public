"""Shared RAG engine instances.

The engine code is shared; each corpus runs as an independent RagInstance with
its own DSN, schema/tables, provider and retrieval/generation chain.
"""

from services.rag_engine.config import RagInstanceConfig, RagTables, literature_config, tool_docs_config

__all__ = ["RagInstanceConfig", "RagTables", "literature_config", "tool_docs_config"]
