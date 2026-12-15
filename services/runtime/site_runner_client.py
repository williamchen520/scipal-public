"""B2b: outbound SiteRunner claim loop (no inbound listener).

The client polls SciPal's /api/bio/site-jobs/claim endpoint with a per-site
runner token, executes the signed bundle locally via SiteRunner, and posts the
result back. It never opens a port and never connects to the SciPal database.
"""
from __future__ import annotations

import dataclasses
import json
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from services.runtime.site_bundle import SiteBundleError
from services.runtime.site_runner import SiteRunner, SiteRunnerError

TERMINAL = {"completed", "failed", "cancelled"}


class SiteRunnerClient:
    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        site: dict[str, Any],
        public_key: Any,
        scratch_root: str,
        runner: Any,
        post: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        timeout: int = 120,
    ) -> None:
        self.base_url = str(base_url or "").rstrip("/")
        self.token = str(token or "")
        self.site = dict(site)
        self.public_key = public_key
        self.scratch_root = str(scratch_root)
        self.runner = runner
        self._post_override = post
        self.sleep = sleep
        self.timeout = int(timeout)

    def post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = path if path.startswith("http") else self.base_url + path
        if self._post_override is not None:
            return self._post_override(path, payload)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={
                "Content-Type": "application/json",
                "X-SCIPAL-Runner-Token": self.token,
            },
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8") or "{}")

    def claim_once(self) -> dict[str, Any] | None:
        response = self.post("/api/bio/site-jobs/claim", {})
        job = response.get("job") if isinstance(response, dict) else None
        if not job:
            return None
        job_id = str(job.get("job_id") or "")
        bundle = job.get("bundle") if isinstance(job.get("bundle"), dict) else {}
        site_runner = SiteRunner(self.site, self.public_key, self.scratch_root, self.runner)
        try:
            audit = site_runner.submit(bundle)
            runner_job_id = str(audit["runner_job_id"])
            for _ in range(300):
                status = site_runner.status(runner_job_id)
                if status.status in TERMINAL:
                    break
                self.sleep(2.0)
            result = site_runner.collect(runner_job_id)
            result_payload = dataclasses.asdict(result)
        except (SiteRunnerError, SiteBundleError, KeyError, ValueError) as exc:
            result_payload = {
                "runner_job_id": "",
                "status": "failed",
                "error_code": "site_runner_error",
                "error_message": str(exc)[:500],
                "actual": {},
                "metrics": {},
                "artifact_refs": [],
                "log_refs": [],
                "started_at": "",
                "finished_at": "",
            }
        completed = self.post(f"/api/bio/site-jobs/{job_id}/complete", {"result": result_payload})
        return {"job_id": job_id, "result": result_payload, "server": completed.get("job") if isinstance(completed, dict) else None}

    def run_forever(self, *, once: bool = False) -> int:
        while True:
            handled = self.claim_once()
            if once:
                return 0 if handled else 0
            if handled is None:
                self.sleep(5.0)
