"""K2.1: docs RAG metadata filter helper."""

from docs_rag.search import matches_filters


def test_filter_matches_tool_docs_only():
    hit = {"source_kind": "tool_doc", "tool_id": "scanpy", "tool_version": "1.12.6", "doc_version": "1.12.6"}
    assert matches_filters(hit, {"source_kind": "tool_doc", "tool_id": "scanpy", "tool_version": "1.12.6"})
    assert not matches_filters(hit, {"source_kind": "internal_doc"})
    assert not matches_filters(hit, {"tool_version": "1.0.0"})
    assert matches_filters(hit, {})
