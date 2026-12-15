"""K7.4: refresh RAG provider health in the registry."""

from __future__ import annotations

import argparse
import json
import time

from services.rag_control.registry import check_health, list_providers


def refresh_provider_health() -> list[dict]:
    results = []
    for provider in list_providers():
        rag_id = str(provider.get("rag_id") or "")
        if not rag_id:
            continue
        result = check_health(rag_id)
        if result:
            results.append(result)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=float, default=30.0)
    args = parser.parse_args()
    while True:
        print(json.dumps({"providers": refresh_provider_health()}, ensure_ascii=False))
        if args.once:
            return 0
        time.sleep(max(1.0, args.interval))


if __name__ == "__main__":
    raise SystemExit(main())
