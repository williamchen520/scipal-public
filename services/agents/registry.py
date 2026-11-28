"""Agent plugin registry (C2). In-memory only."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

import yaml

from services.agents.contracts import AgentManifest, AgentResult, AgentContractError


class AgentAdapter(Protocol):
    manifest: AgentManifest

    def execute(self, task: dict) -> AgentResult: ...


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: dict[str, AgentAdapter] = {}

    def register(self, adapter: AgentAdapter) -> None:
        agent_id = adapter.manifest.agent_id
        if not agent_id:
            raise AgentContractError("agent_id is required")
        if agent_id in self._agents:
            raise AgentContractError(f"duplicate agent_id: {agent_id}")
        self._agents[agent_id] = adapter

    def get(self, agent_id: str) -> AgentAdapter | None:
        return self._agents.get(agent_id)

    def list(self) -> list[AgentAdapter]:
        return [self._agents[key] for key in sorted(self._agents)]

    def load_manifest(self, path: Path) -> AgentManifest:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return AgentManifest.from_dict(data)

    def register_manifest(self, manifest: AgentManifest, adapter: AgentAdapter) -> None:
        if manifest.agent_id != adapter.manifest.agent_id:
            raise AgentContractError("manifest/agent mismatch")
        self.register(adapter)
