"""Optional DSH ACP v1 stdio code-authoring provider.

The provider is deliberately opt-in. Without an explicitly configured ACP
command it raises a configuration error and never becomes a SciPal runtime
dependency.
"""
from __future__ import annotations

import json
import os
import queue
import shlex
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Callable, Sequence

from services.agents.bio_code_contracts import (
    CodeAnalysisRequest,
    CodeAuthoringError,
    CodeAuthoringRequest,
    CodeProposal,
    CodeRepairRequest,
    LocalCodeAuthoringProvider,
)

ACP_PROTOCOL_VERSION = 1


class AcpError(CodeAuthoringError):
    def __init__(self, message: str, code: str = "acp_error") -> None:
        super().__init__(message, code)


class AcpClient:
    """Minimal ACP v1 client over newline-delimited JSON-RPC stdio."""

    def __init__(
        self,
        command: Sequence[str],
        *,
        cwd: str | Path | None = None,
        timeout: float = 120.0,
        permission_handler: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ) -> None:
        self.command = [str(item) for item in command]
        self.cwd = str(cwd) if cwd is not None else None
        self.timeout = max(1.0, float(timeout))
        self.permission_handler = permission_handler
        self._process: subprocess.Popen[str] | None = None
        self._messages: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self._next_id = 1
        self._session_id = ""
        self._initialized = False

    @property
    def session_id(self) -> str:
        return self._session_id

    def start(self) -> "AcpClient":
        if self._process is not None:
            return self
        self._process = subprocess.Popen(
            self.command,
            cwd=self.cwd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        threading.Thread(target=self._read_stdout, daemon=True).start()
        self.request("initialize", {
            "protocolVersion": ACP_PROTOCOL_VERSION,
            "clientCapabilities": {},
        })
        self._initialized = True
        return self

    def _read_stdout(self) -> None:
        assert self._process is not None and self._process.stdout is not None
        try:
            for line in self._process.stdout:
                if not line.strip():
                    continue
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if isinstance(message, dict):
                    self._messages.put(message)
        finally:
            self._messages.put(None)

    def _send(self, payload: dict[str, Any]) -> None:
        if self._process is None or self._process.stdin is None:
            raise AcpError("ACP process is not running", "acp_not_started")
        self._process.stdin.write(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
        )
        self._process.stdin.flush()

    def _handle_server_request(self, message: dict[str, Any]) -> None:
        request_id = message.get("id")
        method = str(message.get("method") or "")
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        if method == "session/request_permission":
            if self.permission_handler is not None:
                result = self.permission_handler(params)
            else:
                result = {"outcome": {"outcome": "cancelled"}}
            self._send({"jsonrpc": "2.0", "id": request_id, "result": result})
            return
        self._send({
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32601, "message": f"unsupported client method: {method}"},
        })

    def _wait_response(self, *, updates: list[dict[str, Any]] | None = None) -> Any:
        deadline = time.monotonic() + self.timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AcpError("ACP request timed out", "acp_timeout")
            try:
                message = self._messages.get(timeout=min(1.0, remaining))
            except queue.Empty:
                continue
            if message is None:
                raise AcpError("ACP process closed stdout", "acp_closed")
            if "id" in message and "method" in message:
                self._handle_server_request(message)
                continue
            if "id" in message and "method" not in message:
                return message
            if message.get("method") == "session/update" and updates is not None:
                params = message.get("params")
                if isinstance(params, dict):
                    updates.append(params)

    def request(self, method: str, params: dict[str, Any] | None = None, *, updates: list[dict[str, Any]] | None = None) -> Any:
        if self._process is None:
            raise AcpError("ACP process is not running", "acp_not_started")
        request_id = self._next_id
        self._next_id += 1
        self._send({
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params or {},
        })
        response = self._wait_response(updates=updates)
        if str(response.get("id")) != str(request_id):
            raise AcpError("ACP response id mismatch", "acp_protocol_error")
        if "error" in response:
            error = response.get("error") if isinstance(response.get("error"), dict) else {}
            raise AcpError(
                f"ACP {method} failed: {error.get('message') or 'unknown error'}",
                "acp_rpc_error",
            )
        return response.get("result")

    def new_session(self, cwd: str | Path | None = None) -> str:
        result = self.request("session/new", {
            "cwd": str(Path(cwd or self.cwd or os.getcwd()).resolve()),
            "mcpServers": [],
        })
        if not isinstance(result, dict) or not result.get("sessionId"):
            raise AcpError("ACP session/new did not return sessionId", "acp_protocol_error")
        self._session_id = str(result["sessionId"])
        return self._session_id

    def prompt(self, text: str) -> str:
        if not self._session_id:
            self.new_session()
        updates: list[dict[str, Any]] = []
        result = self.request("session/prompt", {
            "sessionId": self._session_id,
            "prompt": [{"type": "text", "text": text}],
        }, updates=updates)
        if not isinstance(result, dict):
            raise AcpError("ACP session/prompt returned non-object", "acp_protocol_error")
        chunks: list[str] = []
        for params in updates:
            update = params.get("update")
            if not isinstance(update, dict):
                continue
            if update.get("sessionUpdate") != "agent_message_chunk":
                continue
            content = update.get("content")
            if isinstance(content, dict) and content.get("type") == "text":
                chunks.append(str(content.get("text") or ""))
        return "".join(chunks)

    def close(self) -> None:
        try:
            if self._process is not None and self._session_id:
                self.request("session/close", {"sessionId": self._session_id})
        except Exception:  # noqa: BLE001 - teardown must not hide the first error
            pass
        finally:
            self._session_id = ""
            process = self._process
            self._process = None
            if process is not None:
                try:
                    process.terminate()
                    process.wait(timeout=5)
                except Exception:  # noqa: BLE001
                    try:
                        process.kill()
                    except Exception:  # noqa: BLE001
                        pass
                for stream in (process.stdin, process.stdout):
                    try:
                        stream.close()
                    except Exception:  # noqa: BLE001
                        pass


class DshAcpCodeAuthoringProvider:
    """ACP-backed optional provider; local CodeRAG proposal logic stays in SciPal."""

    def __init__(
        self,
        search: Callable[[str, int], Sequence[dict[str, Any]]],
        *,
        command: Sequence[str] | None = None,
        cwd: str | Path | None = None,
        provider: str = "dsh",
        model: str = "",
        timeout: float = 120.0,
        permission_handler: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ) -> None:
        self.search = search
        self.command = list(command) if command else self._configured_command()
        self.cwd = Path(cwd).resolve() if cwd else None
        self.provider = provider
        self.model = model
        self.timeout = timeout
        self.permission_handler = permission_handler
        self._local = LocalCodeAuthoringProvider(
            search, self.complete, provider=provider, model=model
        )

    @staticmethod
    def _configured_command() -> list[str]:
        raw = os.environ.get("SCIPAL_DSH_ACP_COMMAND", "").strip()
        return shlex.split(raw) if raw else []

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        if not self.command:
            raise CodeAuthoringError(
                "SCIPAL_DSH_ACP_COMMAND is not configured",
                "dsh_provider_not_configured",
            )
        client = AcpClient(
            self.command,
            cwd=self.cwd,
            timeout=self.timeout,
            permission_handler=self.permission_handler,
        )
        try:
            client.start()
            client.new_session(self.cwd)
            text = client.prompt(
                f"System:\n{system_prompt}\n\nUser:\n{user_prompt}"
            )
            if not text.strip():
                raise CodeAuthoringError("ACP returned no assistant text", "acp_empty_response")
            return text
        except CodeAuthoringError:
            raise
        except AcpError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise CodeAuthoringError(str(exc), "dsh_provider_error") from exc
        finally:
            client.close()

    def analyze(self, request: CodeAnalysisRequest):
        return self._local.analyze(request)

    def propose(self, request: CodeAuthoringRequest) -> CodeProposal:
        return self._local.propose(request)

    def propose_tests(self, request: CodeAuthoringRequest) -> CodeProposal:
        return self._local.propose_tests(request)

    def repair(self, request: CodeRepairRequest) -> CodeProposal:
        return self._local.repair(request)
