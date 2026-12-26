"""Optional Pi / TS Agent code-authoring provider boundary.

The TS Agent command receives one JSON request on stdin and returns one JSON
object on stdout with a ``text`` field. SciPal still parses that text as a
proposal and keeps all gates, sandbox, tests and review ownership.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from contextvars import ContextVar
from pathlib import Path
from typing import Callable, Iterable, Sequence

from code_rag.implement import parse_response
from services.agents.bio_code_contracts import (
    CodeAuthoringError,
    CodeAuthoringRequest,
    CodeProposal,
    LocalCodeAuthoringProvider,
)
from services.agents.ts_agent_policy import allowed_tools
from services.runtime.bio_context import ContextPackError
from services.runtime.ts_agent_context import build_context_anchor
from services.security.prompt_guard import assess_prompt_injection, redact_secrets

_ACTIVE_CONTEXT_ANCHOR: ContextVar[str] = ContextVar(
    "scipal_ts_agent_context_anchor", default="",
)

FORBIDDEN_ENV_KEYS = frozenset({
    "SCIPAL_CORE_DSN",
    "SCIPAL_CODE_DSN",
    "SCIPAL_PG_DSN",
    "SCIPAL_AUTH_DSN",
    "SCIPAL_TRACE_DSN",
    "SCIPAL_HUMAN_ACTION_TOKEN",
})


class TsAgentCodeAuthoringProvider(LocalCodeAuthoringProvider):
    """Invoke an external Pi/TS Agent command for code-authoring completions."""

    def __init__(
        self,
        search: Callable[[str, int], Iterable[dict]],
        *,
        command: Sequence[str] | None = None,
        cwd: str | Path | None = None,
        provider: str = "ts_agent",
        model: str = "",
        timeout: float = 120.0,
    ) -> None:
        self.command = list(command) if command else self._configured_command()
        self.cwd = Path(cwd).resolve() if cwd else None
        self.timeout = timeout
        super().__init__(search, self.complete, provider=provider, model=model)

    @staticmethod
    def _configured_command() -> list[str]:
        raw = os.environ.get("SCIPAL_TS_AGENT_COMMAND", "").strip()
        return shlex.split(raw) if raw else []

    def _safe_env(self) -> dict[str, str]:
        env = os.environ.copy()
        for key in list(env):
            if key in FORBIDDEN_ENV_KEYS or re.search(
                r"(SECRET|TOKEN|PASSWORD|PASSWD|API_KEY|APIKEY|DSN)$", key, re.I,
            ):
                env.pop(key, None)
        anchor = _ACTIVE_CONTEXT_ANCHOR.get()
        if anchor:
            env["SCIPAL_TS_AGENT_CONTEXT_ANCHOR"] = anchor
        return env

    def propose(self, request: CodeAuthoringRequest) -> CodeProposal:
        anchor = ""
        if request.context_pack is not None:
            try:
                anchor = json.dumps(
                    build_context_anchor(
                        request.context_pack,
                        allowed_tools=allowed_tools(
                            str(request.context_pack.get("stage") or ""),
                        ),
                    ),
                    ensure_ascii=False,
                    sort_keys=True,
                )
            except ContextPackError as exc:
                raise CodeAuthoringError(str(exc), "invalid_context_pack") from exc
        token = _ACTIVE_CONTEXT_ANCHOR.set(anchor)
        try:
            return super().propose(request)
        finally:
            _ACTIVE_CONTEXT_ANCHOR.reset(token)

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        if not self.command:
            raise CodeAuthoringError(
                "SCIPAL_TS_AGENT_COMMAND is not configured",
                "ts_agent_not_configured",
            )
        system_prompt = redact_secrets(system_prompt)
        user_prompt = redact_secrets(user_prompt)
        risk = assess_prompt_injection(system_prompt + "\n" + user_prompt)
        if risk["blocked"]:
            raise CodeAuthoringError(
                "prompt injection signal detected: " + ", ".join(risk["reasons"]),
                "prompt_injection_blocked",
            )
        payload = {
            "protocol": "scipal.ts-agent.v1",
            "action": "complete",
            "provider": self.provider,
            "model": self.model,
            "system": system_prompt,
            "user": user_prompt,
        }
        try:
            result = subprocess.run(
                self.command,
                input=json.dumps(payload, ensure_ascii=False) + "\n",
                text=True,
                capture_output=True,
                timeout=self.timeout,
                cwd=str(self.cwd) if self.cwd else None,
                env=self._safe_env(),
                encoding="utf-8",
            )
        except subprocess.TimeoutExpired as exc:
            raise CodeAuthoringError("TS Agent timed out", "ts_agent_timeout") from exc
        except OSError as exc:
            raise CodeAuthoringError(str(exc), "ts_agent_failed") from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "TS Agent failed").strip()
            raise CodeAuthoringError(detail[:1000], "ts_agent_failed")
        try:
            response = parse_response(result.stdout)
        except Exception as exc:  # noqa: BLE001 - malformed provider output
            raise CodeAuthoringError(
                "TS Agent returned invalid JSON", "ts_agent_invalid_response",
            ) from exc
        text = response.get("text")
        if not isinstance(text, str) or not text.strip():
            raise CodeAuthoringError(
                "TS Agent returned no assistant text",
                "ts_agent_empty_response",
            )
        return text
