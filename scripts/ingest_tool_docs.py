"""Ingest Markdown tool documentation into the independent tool_docs instance."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from services.rag_engine.tool_docs import ToolDocsEngine


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs", required=True, help="directory containing Markdown files")
    parser.add_argument("--tool-id", required=True)
    parser.add_argument("--tool-version", required=True)
    parser.add_argument("--doc-version", default="")
    parser.add_argument("--source-url", default="")
    parser.add_argument("--license", default="")
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    engine = ToolDocsEngine(device=args.device)
    results = []
    for path in sorted(Path(args.docs).glob("*.md")):
        results.append(engine.ingest_markdown(
            path, tool_id=args.tool_id, tool_version=args.tool_version,
            doc_version=args.doc_version, source_url=args.source_url, license=args.license,
        ))
    print(json.dumps({"docs": len(results), "chunks": sum(item["chunks"] for item in results), "results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
