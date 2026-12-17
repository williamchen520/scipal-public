"""Built-in AgentRegistry wiring shared by the worker and producer."""
from __future__ import annotations

from typing import Any, Iterable

from services.agents.reference.clustering import ReferenceClusteringAgent
from services.agents.registry import AgentRegistry


def build_agent_registry(extra_agents: Iterable[Any] = ()) -> AgentRegistry:
    registry = AgentRegistry()
    registry.register(ReferenceClusteringAgent())
    for adapter in extra_agents:
        registry.register(adapter)
    return registry
