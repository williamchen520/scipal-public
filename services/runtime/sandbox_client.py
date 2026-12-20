"""HTTP client for the local sandbox worker."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any


class SandboxClientError(RuntimeError):
    pass


def _validate_test_target(value: str, language: str) -> str:
    text = str(value or "").strip()
    if language not in {"python", "r", "nextflow"}:
        raise ValueError(f"unsupported sandbox language: {language}")
    if language == "python":
        if not re.fullmatch(r"[A-Za-z0-9_.]+", text):
            raise ValueError("invalid test target")
    elif not text or ".." in text or text.startswith("/") or not re.fullmatch(r"[A-Za-z0-9_./-]+", text):
        raise ValueError("invalid test target")
    return text


def execute_proposal(
    proposal: dict[str, Any], *, test_module: str, language: str = "python",
    image: str = "scipal-app:latest", timeout: int = 60,
    url: str = "", token: str = "",
) -> dict[str, Any]:
    base_url = (url or os.environ.get("SCIPAL_SANDBOX_URL", "")).rstrip("/")
    credential = token or os.environ.get("SCIPAL_SANDBOX_TOKEN", "").strip()
    if not base_url or not credential:
        raise SandboxClientError("sandbox worker is not configured")
    try:
        target = _validate_test_target(test_module, language)
    except ValueError as exc:
        raise SandboxClientError(str(exc)) from exc
    payload = json.dumps({
        "proposal": proposal,
        "test_module": target,
        "language": language,
        "image": image,
        "timeout": max(1, min(int(timeout), 60)),
    }).encode("utf-8")
    request = urllib.request.Request(
        base_url + "/execute", data=payload,
        headers={
            "Content-Type": "application/json",
            "X-SCIPAL-Sandbox-Token": credential,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=max(1, min(int(timeout), 60)) + 15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise SandboxClientError(f"sandbox rejected request: {exc.code} {detail}") from exc
    except (OSError, ValueError, urllib.error.URLError) as exc:
        raise SandboxClientError(f"sandbox unavailable: {exc}") from exc
    if not isinstance(result, dict):
        raise SandboxClientError("sandbox returned a non-object result")
    return result
