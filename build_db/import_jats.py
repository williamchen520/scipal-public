"""JATS XML import wrapper; all writes go to PostgreSQL."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from build_db.jats_parser import parse_file

DEFAULT_DIR = Path(__file__).resolve().parent.parent / "documents_xml"


def import_file(
    conn: Any, xml_path: Path | None = None, paper_id: str | None = None
) -> Dict[str, int]:
    """Compatibility wrapper around the PostgreSQL JATS importer."""
    from build_db.import_jats_pg import import_file as import_pg

    return import_pg(Path(xml_path), paper_id)


def import_dir(
    directory: Path | str = DEFAULT_DIR,
    limit: int = 0,
    resume: bool = False,
) -> Dict[str, int]:
    """Import XML files directly into PostgreSQL."""
    from build_db.import_jats_pg import import_file as import_pg

    directory = Path(directory)
    totals = {"papers": 0, "sections": 0, "paragraphs": 0, "sentences": 0, "links": 0}
    for xml_path in sorted(directory.glob("*.xml")):
        stats = import_pg(xml_path)
        if not stats:
            continue
        totals["papers"] += 1
        for key in ("sections", "paragraphs", "sentences", "links"):
            totals[key] += stats.get(key, 0)
        if limit and totals["papers"] >= limit:
            break
    return totals


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--file")
    parser.add_argument("--dir", default=str(DEFAULT_DIR))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.file:
        print(import_file(None, Path(args.file)))
    else:
        print(import_dir(args.dir, args.limit, args.resume))
