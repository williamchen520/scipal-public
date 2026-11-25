#!/usr/bin/env python3
"""Generate the H5 arbitration daily digest as JSON or Markdown."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.review.tickets import list_tickets


def _age_hours(created_at: str) -> float | None:
    raw = str(created_at or "").replace("Z", "+00:00")
    if not raw:
        return None
    try:
        created = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return round((datetime.now(timezone.utc) - created).total_seconds() / 3600, 1)


def build() -> dict:
    rows = list_tickets(limit=500)
    for row in rows:
        row["age_hours"] = _age_hours(row.get("created_at", ""))
        row["overdue"] = bool(
            row.get("state") in {"pending", "reviewing"}
            and row["age_hours"] is not None
            and row["age_hours"] >= 24
        )
    counts = {
        "total": len(rows),
        "pending": sum(1 for r in rows if r["state"] == "pending"),
        "reviewing": sum(1 for r in rows if r["state"] == "reviewing"),
        "disputed": sum(1 for r in rows if r["state"] == "disputed"),
        "overdue": sum(1 for r in rows if r["overdue"]),
    }
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": counts,
        "tickets": rows,
    }


def markdown(data: dict) -> str:
    c = data["counts"]
    lines = [
        "# SciPal H5 Daily Digest",
        "",
        f"generated_at: {data['generated_at']}",
        f"total: {c['total']}",
        f"pending: {c['pending']}",
        f"reviewing: {c['reviewing']}",
        f"disputed: {c['disputed']}",
        f"overdue: {c['overdue']}",
        "",
        "## Overdue",
        "",
    ]
    overdue = [r for r in data["tickets"] if r["overdue"]]
    lines += [f"- {r['claim_id']} · {r['age_hours']} h" for r in overdue] or ["- none"]
    lines += ["", "## Pending", ""]
    pending = [r for r in data["tickets"] if r["state"] == "pending"]
    lines += [f"- {r['claim_id']} · {r['age_hours']} h" for r in pending] or ["- none"]
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--format", choices=("json", "md"), default="md")
    parser.add_argument("--out", default="")
    parser.add_argument("--fail-on-overdue", action="store_true")
    parser.add_argument("--webhook-url", default=os.environ.get("SCIPAL_H5_DIGEST_WEBHOOK", ""))
    parser.add_argument("--webhook-secret", default=os.environ.get("SCIPAL_H5_DIGEST_WEBHOOK_SECRET", ""))
    parser.add_argument("--webhook-retries", type=int, default=3)
    args = parser.parse_args()
    data = build()
    text = markdown(data) if args.format == "md" else json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(path)
    else:
        print(text, end="")
    if args.webhook_url:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        timestamp = str(int(time.time()))
        headers = {"Content-Type": "application/json", "X-SciPal-Timestamp": timestamp}
        if args.webhook_secret:
            signed = timestamp.encode("ascii") + b"." + body
            signature = hmac.new(
                args.webhook_secret.encode("utf-8"), signed, hashlib.sha256
            ).hexdigest()
            headers["X-SciPal-Signature"] = f"sha256={signature}"
        last_error = None
        for attempt in range(1, max(1, args.webhook_retries) + 1):
            try:
                request = urllib.request.Request(
                    args.webhook_url, data=body, headers=headers, method="POST"
                )
                with urllib.request.urlopen(request, timeout=15) as response:
                    print(f"webhook_status={response.status} attempt={attempt}")
                last_error = None
                break
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                print(f"webhook_attempt={attempt} failed={exc}")
                if attempt < max(1, args.webhook_retries):
                    time.sleep(min(10, 2 ** (attempt - 1)))
        if last_error is not None:
            print("webhook_failed")
            return 3
    if args.fail_on_overdue and data["counts"]["overdue"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
