"""Independent HTTP provider for the tool_docs RagInstance."""

from __future__ import annotations

from flask import Flask, jsonify, request

from services.rag_engine.tool_docs import ToolDocsEngine

_ENGINE: ToolDocsEngine | None = None


def _engine() -> ToolDocsEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = ToolDocsEngine()
    return _ENGINE


def create_app(engine: ToolDocsEngine | None = None) -> Flask:
    app = Flask(__name__)

    def current() -> ToolDocsEngine:
        return engine or _engine()

    @app.get("/health")
    def health():
        try:
            return jsonify({"ok": True, **current().counts()})
        except Exception as exc:  # noqa: BLE001
            return jsonify({"ok": False, "error": str(exc)}), 503

    @app.post("/search")
    def search():
        body = request.get_json(silent=True) or {}
        query = str(body.get("query") or "").strip()
        if not query:
            return jsonify({"error": "query is required"}), 400
        filters = body.get("filters") or {}
        try:
            hits = current().search(
                query, top_k=max(1, min(int(body.get("top_k") or 8), 50)),
                tool_id=str(filters.get("tool_id") or ""),
                tool_version=str(filters.get("tool_version") or ""),
            )
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": str(exc)}), 500
        return jsonify({"hits": [
            {
                "doc_id": hit.get("paper_id"), "path": hit.get("path"), "title": hit.get("title"),
                "heading": hit.get("section_l1"), "text": hit.get("text"), "score": hit.get("score"),
                "source_kind": hit.get("source_kind"), "tool_id": hit.get("tool_id"),
                "tool_version": hit.get("tool_version"), "doc_version": hit.get("doc_version"),
                "source_url": hit.get("source_url"), "license": hit.get("license"),
            }
            for hit in hits
        ]})

    return app


if __name__ == "__main__":
    import os

    create_app().run(host="127.0.0.1", port=int(os.environ.get("SCIPAL_TOOL_DOCS_API_PORT", "5012")))
