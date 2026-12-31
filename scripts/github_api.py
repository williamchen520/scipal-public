"""Retrying GitHub REST helpers shared by gate/publish scripts.

GET/HEAD requests retry transient HTTP statuses (429/5xx) and network
timeouts. Non-idempotent writes (POST comments/statuses, PUT merge) must pass
``retries=0`` and implement their own pre-check/recovery loop so a timed-out
request cannot silently duplicate a write.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any, Callable

API = "https://api.github.com"
DEFAULT_TIMEOUT = 30.0
DEFAULT_RETRIES = 3
DEFAULT_BACKOFF = 1.0
TRANSIENT_STATUS = frozenset({429, 500, 502, 503, 504})


def _decode(raw: bytes) -> Any:
    if not raw:
        return None
    text = raw.decode("utf-8", errors="replace")
    try:
        return json.loads(text)
    except ValueError:
        return text[:2000]


def request_json(
    token: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
    sleep: Callable[[float], None] = time.sleep,
    api: str = API,
) -> tuple[int, Any]:
    """Return ``(status, data)``; network failures return status 0.

    ``status == 0`` carries ``{"error": "..."}`` in ``data``.  The caller
    decides whether a 4xx/5xx/0 result is fatal.
    """
    attempts = max(0, int(retries))
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    url = path if path.startswith(("http://", "https://")) else api + path
    last_error = ""
    for attempt in range(attempts + 1):
        request = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=float(timeout)) as response:
                return response.status, _decode(response.read())
        except urllib.error.HTTPError as exc:
            body = _decode(exc.read())
            if exc.code in TRANSIENT_STATUS and attempt < attempts:
                if backoff > 0:
                    sleep(float(backoff) * (attempt + 1))
                continue
            return exc.code, body
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < attempts:
                if backoff > 0:
                    sleep(float(backoff) * (attempt + 1))
                continue
            return 0, {"error": last_error}
    return 0, {"error": last_error or "request failed"}
