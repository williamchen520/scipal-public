"""S9 Phase 5 HTTP client for the SciPal Orchestrator task API. No scheduler clone."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any


class AgentTaskClient:
    def __init__(self, base_url: str = "", token: str = "", timeout: float = 30) -> None:
        self.base_url = (base_url or os.environ.get("SCIPAL_BASE_URL", "http://127.0.0.1:5000")).rstrip("/")
        self.token = token or os.environ.get("SCIPAL_INTERNAL_TOKEN", "")
        self.timeout = timeout

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["X-SCIPAL-Internal-Token"] = self.token
        request = urllib.request.Request(self.base_url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"SciPal HTTP {exc.code}: {detail[:300]}") from None

    def create(self, *, mode: str, type: str, input: dict[str, Any], idempotency_key: str = "") -> dict[str, Any]:
        body = {"mode": mode, "type": type, "input": input}
        if idempotency_key:
            body["idempotency_key"] = idempotency_key
        return self._request("POST", "/api/agent-tasks", body)

    def get(self, task_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/agent-tasks/{task_id}")

    def cancel(self, task_id: str) -> dict[str, Any]:
        return self._request("POST", f"/api/agent-tasks/{task_id}/cancel", {})

    def decide(self, task_id: str, decision: str, *, actor: str = "human", reason: str = "") -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/agent-tasks/{task_id}/decision",
            {"decision": decision, "actor": actor, "reason": reason},
        )

    def wait(self, task_id: str, *, interval: float = 2.0, timeout: float = 3600) -> dict[str, Any]:
        deadline = time.time() + max(1, timeout)
        last = None
        while time.time() < deadline:
            task = self.get(task_id)
            status = str(task.get("status") or "")
            if status != last:
                last = status
            if status in {"completed", "failed", "cancelled", "waiting_human"}:
                return task
            time.sleep(max(0.5, interval))
        raise TimeoutError(f"task {task_id} not terminal within {timeout}s")
