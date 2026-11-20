#!/usr/bin/env python3
"""Cron-friendly health alerts for SciPal.

Checks queue backlog, backup freshness, disk usage, and optionally the
`/api/evidence/search` P95. Uses the same webhook alerter as the app.

Environment:
  SCIPAL_ALERT_WEBHOOK_URL
  SCIPAL_ALERT_QUEUE_PENDING_MAX=100
  SCIPAL_ALERT_BACKUP_MAX_AGE_HOURS=26
  SCIPAL_ALERT_DISK_MAX_PERCENT=85
  SCIPAL_ALERT_P95_MS=2000
  SCIPAL_API_TOKEN (for --p95)
  SCIPAL_API_URL=http://127.0.0.1:5000
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.observability.alerting import Alert, WebhookAlerter  # noqa: E402


def check_queue(dsn: str, threshold: int) -> list[Alert]:
    if not dsn:
        return []
    try:
        import psycopg
    except Exception:
        return []
    alerts: list[Alert] = []
    try:
        with psycopg.connect(dsn, connect_timeout=5) as conn:
            with conn.cursor() as cur:
                for table in ("tasks", "ingest_tasks"):
                    cur.execute(
                        f"SELECT count(*) FROM {table} WHERE status IN ('queued', 'pending')"
                    )
                    count = int(cur.fetchone()[0])
                    if count > threshold:
                        alerts.append(
                            Alert(
                                rule="queue_backlog",
                                target=table,
                                severity="page",
                                summary=f"{table} pending above threshold",
                                details={"table": table, "pending": count, "threshold": threshold},
                            )
                        )
    except Exception as exc:
        alerts.append(
            Alert(
                rule="queue_unavailable",
                target="postgres",
                severity="warn",
                summary="queue check failed",
                details={"error": str(exc)[:200]},
            )
        )
    return alerts


def check_backup(backup_dir: Path, max_age_hours: float) -> list[Alert]:
    if not backup_dir.exists():
        return [
            Alert(
                rule="backup_missing",
                target=str(backup_dir),
                severity="page",
                summary="backup directory does not exist",
                details={"backup_dir": str(backup_dir)},
            )
        ]
    files = [path for path in backup_dir.rglob("*") if path.is_file()]
    if not files:
        return [
            Alert(
                rule="backup_missing",
                target=str(backup_dir),
                severity="page",
                summary="backup directory is empty",
                details={"backup_dir": str(backup_dir)},
            )
        ]
    latest = max(path.stat().st_mtime for path in files)
    age_hours = (time.time() - latest) / 3600
    if age_hours > max_age_hours:
        return [
            Alert(
                rule="backup_stale",
                target=str(backup_dir),
                severity="page",
                summary="latest backup is older than threshold",
                details={"age_hours": round(age_hours, 2), "threshold_hours": max_age_hours},
            )
        ]
    return []


def check_disk(path: Path, max_percent: float) -> list[Alert]:
    usage = shutil.disk_usage(str(path))
    percent = usage.used / usage.total * 100 if usage.total else 0
    if percent > max_percent:
        return [
            Alert(
                rule="disk_high",
                target=str(path),
                severity="warn",
                summary="disk usage above threshold",
                details={"used_percent": round(percent, 2), "threshold_percent": max_percent},
            )
        ]
    return []


def check_p95(api_url: str, token: str, threshold_ms: float, samples: int = 8) -> list[Alert]:
    if not api_url:
        return []
    times: list[float] = []
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    for _ in range(samples):
        body = b'{"query":"EGFR inhibitor resistance","top_k":10}'
        request = urllib.request.Request(
            api_url.rstrip("/") + "/api/evidence/search",
            data=body,
            method="POST",
            headers=headers,
        )
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                response.read()
                if response.status != 200:
                    continue
        except Exception:
            continue
        times.append((time.perf_counter() - start) * 1000)
    if not times:
        return [
            Alert(
                rule="p95_probe_failed",
                target="/api/evidence/search",
                severity="warn",
                summary="no successful latency samples",
                details={"samples": samples},
            )
        ]
    ordered = sorted(times)
    p95 = ordered[max(0, int(len(ordered) * 0.95) - 1)]
    if p95 > threshold_ms:
        return [
            Alert(
                rule="p95_high",
                target="/api/evidence/search",
                severity="warn",
                summary="P95 above threshold",
                details={"p95_ms": round(p95, 1), "threshold_ms": threshold_ms, "n": len(times)},
            )
        ]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", default=os.environ.get("SCIPAL_PG_CORPUS_DSN") or os.environ.get("SCIPAL_PG_DSN", ""))
    parser.add_argument("--backup-dir", default=str(ROOT / "backups"))
    parser.add_argument("--disk-path", default=str(ROOT))
    parser.add_argument("--p95", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    alerts: list[Alert] = []
    alerts += check_queue(args.dsn, int(os.environ.get("SCIPAL_ALERT_QUEUE_PENDING_MAX", "100")))
    alerts += check_backup(Path(args.backup_dir), float(os.environ.get("SCIPAL_ALERT_BACKUP_MAX_AGE_HOURS", "26")))
    alerts += check_disk(Path(args.disk_path), float(os.environ.get("SCIPAL_ALERT_DISK_MAX_PERCENT", "85")))
    if args.p95:
        alerts += check_p95(
            os.environ.get("SCIPAL_API_URL", "http://127.0.0.1:5000"),
            os.environ.get("SCIPAL_API_TOKEN", ""),
            float(os.environ.get("SCIPAL_ALERT_P95_MS", "2000")),
        )

    if not alerts:
        print("health-alerts: OK")
        return 0

    url = os.environ.get("SCIPAL_ALERT_WEBHOOK_URL", "").strip()
    for alert in alerts:
        print(f"health-alerts: {alert.rule} {alert.target} {alert.summary}")
    if not url or args.dry_run:
        print("health-alerts: webhook not sent (no URL or --dry-run)")
        return 0
    alerter = WebhookAlerter(url, background=False)
    for alert in alerts:
        alerter.emit(alert)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
