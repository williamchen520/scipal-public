"""Build code-unit embeddings in scipal_code (P3)."""

from __future__ import annotations

import argparse
import json
import os
from typing import Any

from code_rag.db import connection

MODEL = os.environ.get("SCIPAL_CODE_EMBED_MODEL", "models/bge-small-zh-v1.5")
SKIP_TYPES = ("file",)
REVISION = os.environ.get("SCIPAL_CODE_EMBED_REVISION", "7999e1d3359715c523056ef9478215996d62a620")


def index_library(
    dsn: str,
    library_id: str,
    snapshot_id: str = "",
    *,
    model_name: str = "",
    device: str = "",
    batch_size: int = 32,
) -> dict[str, Any]:
    """Embed code units for a library/snapshot, one 500-unit batch per commit."""
    if not dsn:
        raise ValueError("SCIPAL_CODE_DSN is required")
    model_name = model_name or MODEL
    device = device or os.environ.get("SCIPAL_CODE_DEVICE", "cuda")
    batch_size = max(1, min(int(batch_size), 256))
    from sentence_transformers import SentenceTransformer

    with connection(dsn) as conn:
        run = conn.execute(
            "INSERT INTO code_rag.code_ingest_runs (library_id,snapshot_id,status) "
            "VALUES (%s,%s,'running') RETURNING run_id",
            (library_id, snapshot_id),
        ).fetchone()["run_id"]
        conn.commit()

    model = None
    total = 0
    last_unit = ""
    try:
        model = SentenceTransformer(
            model_name, device=device, revision=REVISION if "/" in model_name else None
        )
        while True:
            params: list[Any] = [library_id]
            where = "library_id=%s AND unit_type <> 'file'"
            if snapshot_id:
                where += " AND snapshot_id=%s"
                params.append(snapshot_id)
            where += " AND unit_id > %s"
            params.append(last_unit)
            with connection(dsn) as conn:
                rows = conn.execute(
                    f"SELECT unit_id, symbol_name, text FROM code_rag.code_units "
                    f"WHERE {where} ORDER BY unit_id LIMIT 500",
                    tuple(params),
                ).fetchall()
                if not rows:
                    break
                vectors = model.encode(
                    [f"{row['symbol_name']}\n{row['text'][:4000]}" for row in rows],
                    batch_size=batch_size,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
                conn.executemany(
                    "INSERT INTO code_rag.code_embeddings (unit_id, library_id, model, embedding) "
                    "VALUES (%s,%s,%s,%s::vector) ON CONFLICT (unit_id) DO UPDATE SET "
                    "embedding=EXCLUDED.embedding, model=EXCLUDED.model",
                    [
                        (row["unit_id"], library_id, model_name, json.dumps(vector.tolist()))
                        for row, vector in zip(rows, vectors)
                    ],
                )
                conn.execute(
                    "UPDATE code_rag.code_ingest_runs SET units=%s, finished_at=now() WHERE run_id=%s",
                    (total + len(rows), run),
                )
                conn.commit()
                total += len(rows)
                last_unit = str(rows[-1]["unit_id"])
        with connection(dsn) as conn:
            conn.execute(
                "UPDATE code_rag.code_ingest_runs SET status='completed', units=%s, finished_at=now() "
                "WHERE run_id=%s",
                (total, run),
            )
            conn.commit()
    except Exception as exc:  # noqa: BLE001
        try:
            with connection(dsn) as conn:
                conn.execute(
                    "UPDATE code_rag.code_ingest_runs SET status='failed', units=%s, "
                    "finished_at=now(), error=%s WHERE run_id=%s",
                    (total, str(exc)[:500], run),
                )
                conn.commit()
        except Exception:  # noqa: BLE001
            pass
        raise
    return {
        "run_id": run,
        "units": total,
        "library_id": library_id,
        "snapshot_id": snapshot_id,
        "model": model_name,
        "dim": model.get_embedding_dimension() if model is not None else 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", default=os.environ.get("SCIPAL_CODE_DSN", ""))
    parser.add_argument("--library-id", required=True)
    parser.add_argument("--snapshot-id", default="")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--device", default=os.environ.get("SCIPAL_CODE_DEVICE", "cuda"))
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()
    if not args.dsn:
        raise SystemExit("SCIPAL_CODE_DSN is required")
    result = index_library(
        args.dsn,
        args.library_id,
        args.snapshot_id,
        model_name=args.model,
        device=args.device,
        batch_size=args.batch_size,
    )
    print(
        f"CODE_RAG_INDEX_OK units={result['units']} library={args.library_id} "
        f"dim={result['dim']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
