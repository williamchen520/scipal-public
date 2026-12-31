#!/bin/sh
set -eu

MODE="${APP_MODE:-PROD_MODE}"
PORT="${PORT:-5000}"

if [ "$(id -u)" = "0" ]; then
  echo "SciPal refuses to run as root; use the image's scipal user (UID 10001)." >&2
  exit 3
fi

for dir in data documents documents_xml logs; do
  if [ ! -d "$dir" ]; then
    mkdir -p "$dir" 2>/dev/null || true
  fi
  if [ ! -w "$dir" ]; then
    echo "scipal cannot write /app/$dir. chown -R 10001:10001 <host-mounted-dir> and retry." >&2
    exit 3
  fi
done

case "$MODE" in
  DEV_MODE|dev)
    echo "WARNING: SciPal mode: DEV_MODE (Flask development server)"
    exec python api_server.py
    ;;
  PROD_MODE|prod)
    if [ -z "${SCIPAL_AUDIT_HMAC_KEY:-}" ]; then
      echo "SCIPAL_AUDIT_HMAC_KEY is required in PROD_MODE" >&2
      exit 1
    fi
    echo "SciPal mode: PROD_MODE (gunicorn)"
    exec gunicorn \
      --bind "0.0.0.0:${PORT}" \
      --workers "${GUNICORN_WORKERS:-1}" \
      --threads "${GUNICORN_THREADS:-4}" \
      --timeout "${GUNICORN_TIMEOUT:-300}" \
      --graceful-timeout "${GUNICORN_GRACEFUL_TIMEOUT:-30}" \
      --access-logfile - \
      --access-logformat '%(h)s %(l)s %(u)s %(t)s "%(m)s %(U)s" %(s)s %(b)s' \
      --error-logfile - \
      api_server:app
    ;;
  *)
    echo "Invalid APP_MODE='$MODE'; use DEV_MODE or PROD_MODE" >&2
    exit 2
    ;;
esac
