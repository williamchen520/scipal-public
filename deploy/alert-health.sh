#!/usr/bin/env bash
# Simple loop runner for hosts without systemd.
# Usage: SCIPAL_ALERT_INTERVAL_SECONDS=300 deploy/alert-health.sh
set -euo pipefail
cd "$(dirname "$0")/.."
interval="${SCIPAL_ALERT_INTERVAL_SECONDS:-300}"
while true; do
  python scripts/alert_health.py "$@"
  sleep "$interval"
done
